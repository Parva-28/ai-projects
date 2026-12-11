"""Project 1 (RAG): map a Python repo by its imports, then answer questions with it.

Usage (from the ai-projects folder):
    python project1_codemap/codemap.py build requests/src/requests
    python project1_codemap/codemap.py files "How does requests follow redirects?" [--no-graph]
    python project1_codemap/codemap.py ask   "How does requests follow redirects?" [--no-graph]

build  reads every .py file, links files by their imports, and writes
       codemap.json and codemap.png next to this script (free, no AI).
files  shows which files retrieval picks for a question (free, no AI).
ask    sends those files to the model and prints its answer.
--no-graph turns off the map, leaving plain keyword retrieval to compare against.
"""
from __future__ import annotations

import argparse
import ast
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Any

PROJECT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_DIR.parent))  # lets `import llm` find ai-projects/llm.py

from llm import LLMError  # noqa: E402

MAP_PATH = PROJECT_DIR / "codemap.json"
IMAGE_PATH = PROJECT_DIR / "codemap.png"
SKIP_DIRS = {".git", ".venv", "venv", "env", ".tox", "node_modules", "__pycache__",
             "build", "dist", "site-packages"}

TOP_K = 3                 # best keyword matches to keep
GRAPH_SEEDS = 2           # how many of those to expand through the import map
GRAPH_EXTRA = 3           # most neighbour files the map may add
PATH_WEIGHT = 3           # a word in the file's path counts this many times
DOC_CHARS = 1000          # docstring text kept per file
MAX_CHARS_PER_FILE = 8000 # code sent to the model per file
HEADER_CHARS = 1200       # a file's opening (docstring, imports) always goes first
NAME_MATCH_WEIGHT = 3     # a question word in a function's name counts more than one in its body
BODY_MATCH_CAP = 5        # stops one long function winning just by repeating a word
MIN_PART_CHARS = 400      # a function that doesn't fit is cut to what's left, if at least this much
CUT_MARK = "    # ... (rest of this function not shown)\n"
BM25_K1, BM25_B = 1.2, 0.75

STOPWORDS = {
    "the", "and", "for", "are", "how", "what", "where", "which", "when", "why", "who",
    "does", "did", "with", "from", "into", "that", "this", "its", "can", "you", "your",
    "there", "their", "about", "have", "has", "any", "all", "one", "not", "use", "used",
    "using", "some", "they", "them", "then", "than", "also", "only", "way", "code",
}
SUFFIX_RULES = (("ies", "y"), ("ie", "y"), ("ing", ""), ("ed", ""), ("es", ""),
                ("er", ""), ("e", ""), ("s", ""))
MIN_STEM = 4

SYSTEM_PROMPT = "You explain codebases to newcomers. Be clear and brief."


class CodeMapError(RuntimeError):
    """A problem with the repo or the saved map, with a message for the user."""


# ---------- Reading the repo ----------------------------------------------------

def package_prefix(root: Path) -> list[str]:
    """If `root` is itself a package, return its dotted parents, e.g. ['requests']."""
    names: list[str] = []
    folder = root
    while (folder / "__init__.py").exists():
        names.insert(0, folder.name)
        folder = folder.parent
    return names


def module_name(rel_path: PurePosixPath, prefix: list[str]) -> str:
    parts = prefix + list(rel_path.with_suffix("").parts)
    if parts and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def summarize_source(source: str, module: str, is_package: bool) -> dict[str, Any] | None:
    """What one file defines and imports, or None if it does not parse."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    names: list[str] = []
    member_docs: list[str] = []
    imports: list[dict[str, Any]] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.append(node.name)
            doc = ast.get_docstring(node)
            if doc:
                member_docs.append(doc.strip().splitlines()[0])
        elif isinstance(node, ast.Import):
            imports.extend({"module": alias.name, "level": 0, "names": []} for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.append({"module": node.module or "", "level": node.level,
                            "names": [alias.name for alias in node.names]})
    return {
        "module": module,
        "is_package": is_package,
        "names": names,
        "doc": (ast.get_docstring(tree) or "")[:DOC_CHARS],
        "member_docs": " ".join(member_docs)[:DOC_CHARS],
        "imports": imports,
        "lines": source.count("\n") + 1,
    }


def scan_repo(root: Path) -> tuple[dict[str, dict[str, Any]], list[str]]:
    """Summaries of every parseable .py file under root (keyed by relative path), and the files skipped."""
    prefix = package_prefix(root)
    files: dict[str, dict[str, Any]] = {}
    skipped: list[str] = []
    for path in sorted(root.rglob("*.py")):
        rel_path = PurePosixPath(path.relative_to(root).as_posix())
        if SKIP_DIRS.intersection(rel_path.parts[:-1]):
            continue
        # utf-8-sig: files saved by Notepad start with a byte-order mark that ast can't parse
        source = path.read_text(encoding="utf-8-sig", errors="replace")
        info = summarize_source(source, module_name(rel_path, prefix), path.name == "__init__.py")
        if info is None:
            skipped.append(str(rel_path))
        else:
            files[str(rel_path)] = info
    return files, skipped


# ---------- Imports become edges (the map) -----------------------------------------

def own_top_names(files: dict[str, dict[str, Any]]) -> set[str]:
    """Names an absolute import must start with to point inside this repo."""
    names: set[str] = set()
    for info in files.values():
        parts = [p for p in info["module"].split(".") if p]
        if info["is_package"]:
            names.update(parts)
        elif len(parts) == 1:
            names.add(parts[0])
    return names


def absolute_module(info: dict[str, Any], imp: dict[str, Any]) -> str:
    """Turn a relative import such as `from ..x import y` into a dotted path."""
    if not imp["level"]:
        return imp["module"]
    parts = [p for p in info["module"].split(".") if p]
    package = parts if info["is_package"] else parts[:-1]
    if imp["level"] > 1:
        package = package[: max(len(package) - (imp["level"] - 1), 0)]
    return ".".join(p for p in [*package, imp["module"]] if p)


def find_module(dotted: str, modules: dict[str, str]) -> str | None:
    """The file for a dotted name, falling back to its parent package or a unique suffix match."""
    parts = dotted.split(".")
    while parts:
        name = ".".join(parts)
        if name in modules:
            return modules[name]
        suffix_hits = [m for m in modules if m.endswith("." + name)]
        if len(suffix_hits) == 1:
            return modules[suffix_hits[0]]
        parts.pop()
    return None


def import_targets(info: dict[str, Any], imp: dict[str, Any], modules: dict[str, str],
                   own_names: set[str]) -> set[str]:
    """Files in this repo that one import statement points at."""
    if not imp["level"] and imp["module"].split(".")[0] not in own_names:
        return set()  # os, json, urllib3 ... live outside this repo
    base = absolute_module(info, imp)
    targets = set()
    for name in imp["names"]:  # `from . import utils` names a submodule
        if name != "*":
            submodule = modules.get(f"{base}.{name}" if base else name)
            if submodule:
                targets.add(submodule)
    if not targets and base:
        found = find_module(base, modules)
        if found:
            targets.add(found)
    return targets


def build_edges(files: dict[str, dict[str, Any]]) -> list[tuple[str, str]]:
    """(importer, imported) pairs between files of this repo."""
    modules = {info["module"]: rel for rel, info in files.items()}
    own_names = own_top_names(files)
    edges = set()
    for rel, info in files.items():
        for imp in info["imports"]:
            for target in import_targets(info, imp, modules, own_names):
                if target != rel:
                    edges.add((rel, target))
    return sorted(edges)


def draw_map(files: list[str], edges: list[tuple[str, str]], out_path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")  # draw straight to a file, no window
    import matplotlib.pyplot as plt
    import networkx as nx

    graph = nx.DiGraph()
    graph.add_nodes_from(files)
    graph.add_edges_from(edges)
    sizes = [250 + 60 * graph.in_degree(node) for node in graph]  # bigger = imported by more files
    layout = nx.spring_layout(graph, k=2 / math.sqrt(max(len(graph), 1)), seed=42)
    plt.figure(figsize=(14, 10))
    nx.draw_networkx(graph, layout, node_size=sizes, node_color="#4C78A8", edge_color="#B0B0B0",
                     font_size=8, arrows=True, arrowsize=10)
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close()


def build(repo: str, map_path: Path | None = None, image_path: Path | None = None) -> dict[str, Any]:
    root = Path(repo).resolve()
    if not root.is_dir():
        raise CodeMapError(f"Folder not found: {repo}")
    files, skipped = scan_repo(root)
    if not files:
        raise CodeMapError(f"No Python files found in {root}")
    edges = build_edges(files)
    data = {"root": str(root), "files": files, "edges": [list(edge) for edge in edges], "skipped": skipped}
    (map_path or MAP_PATH).write_text(json.dumps(data, indent=1), encoding="utf-8")
    draw_map(list(files), edges, image_path or IMAGE_PATH)
    return data


def load_map(map_path: Path | None = None) -> dict[str, Any]:
    path = map_path or MAP_PATH
    if not path.exists():
        raise CodeMapError("No code map yet. Run: python project1_codemap/codemap.py build <path/to/repo>")
    return json.loads(path.read_text(encoding="utf-8"))


# ---------- Retrieval: keyword ranking (BM25), then a walk along the map ----------

def split_words(text: str) -> list[str]:
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text)  # CookieJar -> Cookie Jar
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 2 and w not in STOPWORDS]


def stem(word: str) -> str:
    """Crude suffix stripping so 'redirects', 'headers' and 'cookies' meet their singulars."""
    for _ in range(2):
        for suffix, replacement in SUFFIX_RULES:
            if word.endswith(suffix) and len(word) - len(suffix) >= MIN_STEM:
                word = word[: -len(suffix)] + replacement
                break
    return word


def file_terms(rel: str, info: dict[str, Any]) -> Counter:
    body = " ".join(info["names"]) + " " + info["doc"] + " " + info["member_docs"]
    terms = Counter(stem(w) for w in split_words(body))
    for word in split_words(" ".join(PurePosixPath(rel).with_suffix("").parts)):
        terms[stem(word)] += PATH_WEIGHT
    return terms


def keyword_scores(question: str, files: dict[str, dict[str, Any]]) -> dict[str, float]:
    """BM25 score of every file for the question's words."""
    terms = {rel: file_terms(rel, info) for rel, info in files.items()}
    query = {stem(w) for w in split_words(question)}
    count = len(terms)
    avg_len = sum(sum(t.values()) for t in terms.values()) / max(count, 1)
    doc_freq = {q: sum(1 for t in terms.values() if t[q]) for q in query}
    scores = {}
    for rel, counts in terms.items():
        length_norm = BM25_K1 * (1 - BM25_B + BM25_B * sum(counts.values()) / max(avg_len, 1))
        score = 0.0
        for q in query:
            if counts[q]:
                idf = math.log(1 + (count - doc_freq[q] + 0.5) / (doc_freq[q] + 0.5))
                score += idf * counts[q] * (BM25_K1 + 1) / (counts[q] + length_norm)
        scores[rel] = score
    return scores


def retrieve(question: str, use_graph: bool = True, data: dict[str, Any] | None = None) -> list[str]:
    """The files to send the model: best keyword matches, plus their map neighbours."""
    data = data or load_map()
    scores = keyword_scores(question, data["files"])
    ranked = [rel for rel in sorted(scores, key=scores.get, reverse=True) if scores[rel] > 0]
    picked = ranked[:TOP_K]
    if not use_graph:
        return picked
    neighbours: list[str] = []
    for seed in picked[:GRAPH_SEEDS]:
        for importer, imported in data["edges"]:
            other = imported if importer == seed else importer if imported == seed else None
            if other and other not in picked and other not in neighbours \
                    and PurePosixPath(other).name != "__init__.py":
                neighbours.append(other)
    neighbours.sort(key=lambda rel: scores.get(rel, 0.0), reverse=True)  # most relevant neighbours first
    return picked + neighbours[:GRAPH_EXTRA]


def function_spans(source: str) -> list[tuple[int, int, str]]:
    """(first line, last line, name) of every function, including methods, numbered from 1."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []
    spans = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            first = min([d.lineno for d in node.decorator_list] + [node.lineno])
            spans.append((first, node.end_lineno or node.lineno, node.name))
    # keep only outermost functions, so a nested helper isn't sent twice
    return [s for s in spans if not any(o != s and o[0] <= s[0] and s[1] <= o[1] for o in spans)]


def same_word(term: str, word: str) -> bool:
    """Equal, or one is a prefix of the other, so 'authorization' meets the 'auth' in rebuild_auth."""
    short, long = sorted((term, word), key=len)
    return len(short) >= MIN_STEM and long.startswith(short)


def relevance(question_terms: set[str], name: str, body: str) -> int:
    name_terms = {stem(w) for w in split_words(name)}
    body_terms = Counter(stem(w) for w in split_words(body))
    score = 0
    for term in question_terms:
        in_name = any(same_word(term, word) for word in name_terms)
        body_hits = sum(n for word, n in body_terms.items() if same_word(term, word))
        score += NAME_MATCH_WEIGHT * in_name + min(body_hits, BODY_MATCH_CAP)
    return score


def relevant_code(source: str, question: str, budget: int = MAX_CHARS_PER_FILE) -> str:
    """The file's opening plus the functions that best match the question, in file order.

    Long files are cut down this way instead of keeping only their first `budget`
    characters, which can leave out exactly the function the question is about.
    """
    if len(source) <= budget:
        return source
    lines = source.splitlines(keepends=True)
    header_lines, size = 0, 0
    while header_lines < len(lines) and size + len(lines[header_lines]) <= HEADER_CHARS:
        size += len(lines[header_lines])
        header_lines += 1
    header = "".join(lines[:header_lines])

    terms = {stem(w) for w in split_words(question)}
    scored = []
    for first, last, name in function_spans(source):
        first = max(first, header_lines + 1)  # don't repeat lines the header already shows
        if first > last:
            continue
        body = "".join(lines[first - 1:last])
        score = relevance(terms, name, body)
        if score:
            scored.append((score, first, last, body))
    if not scored:
        return source[:budget]  # nothing matches: the start of the file is the best guess

    remaining = budget - len(header)
    chosen = []
    for score, first, last, body in sorted(scored, key=lambda item: -item[0]):
        if len(body) <= remaining:
            chosen.append((first, last, body))
            remaining -= len(body)
        elif remaining >= MIN_PART_CHARS:
            # too long for what's left: send its start (signature, docstring) rather than drop it
            cut = body[:remaining]
            cut = cut[: cut.rfind("\n") + 1] or cut  # end on a whole line when there is one
            chosen.append((first, first + cut.count("\n") - 1, cut + CUT_MARK))
            break
    parts = [header]
    for first, last, body in sorted(chosen):
        parts.append(f"\n# ... (lines {first}-{last})\n{body}")
    return "".join(parts)


def build_context(picked: list[str], data: dict[str, Any], question: str) -> str:
    root = Path(data["root"])
    blocks = []
    for rel in picked:
        imports = sorted(imported for importer, imported in data["edges"] if importer == rel)
        try:
            source = (root / rel).read_text(encoding="utf-8-sig", errors="replace")
        except OSError as exc:
            raise CodeMapError(f"Could not read {rel} ({exc}). If the repo moved or changed, rebuild the map.") from exc
        code = relevant_code(source, question)
        blocks.append(f"=== FILE {rel} (imports: {', '.join(imports) or 'none'}) ===\n{code}")
    return "\n\n".join(blocks)


def ask(question: str, use_graph: bool = True) -> tuple[list[str], str]:
    """Retrieve files for the question and have the model answer from them only."""
    from llm import ask as ask_model

    data = load_map()
    picked = retrieve(question, use_graph, data)
    if not picked:
        return picked, "No file in the map matches the words in this question. Try rewording it."
    prompt = (
        "Answer the question using only the files below. Long files show only the parts that "
        "match the question; '# ... (lines a-b)' marks where each part sits. Name the file and "
        "the function or class your answer comes from. If the files do not contain the answer, say so.\n\n"
        f"Question: {question}\n\n{build_context(picked, data, question)}"
    )
    return picked, ask_model(prompt, system=SYSTEM_PROMPT)


# ---------- Command line -----------------------------------------------------------

def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    build_cmd = commands.add_parser("build", help="map a repo (free)")
    build_cmd.add_argument("repo", help="folder with the Python code, e.g. requests/src/requests")
    for name, help_text in (("files", "show the files retrieval picks (free)"),
                            ("ask", "answer a question with the AI")):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("question")
        command.add_argument("--no-graph", action="store_true", help="plain keyword retrieval only")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # model answers may hold any character
    args = parse_args(argv)
    try:
        if args.command == "build":
            data = build(args.repo)
            print(f"Mapped {len(data['files'])} files and {len(data['edges'])} import links -> {MAP_PATH.name}")
            if data["skipped"]:
                print(f"Skipped {len(data['skipped'])} file(s) that don't parse: {', '.join(data['skipped'])}")
            print(f"Saved {IMAGE_PATH.name}")
        elif args.command == "files":
            print(retrieve(args.question, use_graph=not args.no_graph))
        else:
            picked, answer = ask(args.question, use_graph=not args.no_graph)
            print("Files used:", ", ".join(picked) or "none", flush=True)
            print(answer)
    except (CodeMapError, LLMError) as exc:
        sys.exit(f"Error: {exc}")


if __name__ == "__main__":
    main()
