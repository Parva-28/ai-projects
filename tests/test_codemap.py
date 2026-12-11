import json

import pytest

import codemap
import llm


@pytest.fixture
def shop_repo(tmp_path):
    """A tiny package with relative, absolute, submodule and standard-library imports."""
    package = tmp_path / "shop"
    (package / "payments").mkdir(parents=True)
    (package / "__init__.py").write_text('"""Shop package."""\nfrom . import cart\n')
    (package / "cart.py").write_text(
        '"""Shopping cart."""\nimport json\nfrom .pricing import total_price\nfrom shop.payments import card\n\n'
        'class Cart:\n    """Holds items."""\n    def add_item(self, item):\n        return item\n')
    (package / "pricing.py").write_text(
        '"""Price calculations and discounts."""\n\ndef total_price(items):\n    """Sum prices after discounts."""\n'
        '    return 0\n\ndef apply_discount(price, code):\n    return price\n')
    (package / "payments" / "__init__.py").write_text("")
    (package / "payments" / "card.py").write_text(
        '"""Card payments."""\nfrom ..pricing import total_price\n\ndef charge_card(cart):\n    return cart\n')
    (package / "broken.py").write_text("def oops(:\n")
    return package


@pytest.fixture
def shop_map(shop_repo, tmp_path):
    return codemap.build(str(shop_repo), tmp_path / "map.json", tmp_path / "map.png")


def test_scan_names_modules_with_package_prefix_and_skips_broken_files(shop_repo):
    files, skipped = codemap.scan_repo(shop_repo)

    assert "broken.py" not in files and skipped == ["broken.py"]
    assert files["cart.py"]["module"] == "shop.cart"
    assert files["payments/__init__.py"]["module"] == "shop.payments"
    assert "Cart" in files["cart.py"]["names"]


def test_edges_follow_relative_absolute_and_submodule_imports_but_not_stdlib(shop_repo):
    edges = set(codemap.build_edges(codemap.scan_repo(shop_repo)[0]))

    assert edges == {
        ("__init__.py", "cart.py"),          # from . import cart
        ("cart.py", "pricing.py"),           # from .pricing import total_price
        ("cart.py", "payments/card.py"),     # from shop.payments import card
        ("payments/card.py", "pricing.py"),  # from ..pricing import total_price
    }


def test_files_saved_with_a_byte_order_mark_are_still_mapped(shop_repo):
    (shop_repo / "notes.py").write_bytes(b'\xef\xbb\xbf"""Saved by Notepad."""\ndef reminder():\n    pass\n')

    files, skipped = codemap.scan_repo(shop_repo)

    assert "reminder" in files["notes.py"]["names"]
    assert skipped == ["broken.py"]


def test_asking_after_the_repo_moved_explains_how_to_fix_it(shop_map):
    moved = {**shop_map, "root": shop_map["root"] + "_moved"}

    with pytest.raises(codemap.CodeMapError, match="rebuild the map"):
        codemap.build_context(["pricing.py"], moved, "discounts")


def long_module():
    filler = "".join(f"def helper_{n}():\n    return {n}  # padding padding padding\n\n" for n in range(150))
    target = 'def resolve_redirects(response):\n    """Follow each redirect."""\n    return response\n'
    return '"""A long module."""\nimport os\n\n' + filler + target


def test_long_files_send_the_function_the_question_is_about():
    source = long_module()
    assert source.index("def resolve_redirects") > 6000

    code = codemap.relevant_code(source, "How are redirects followed?", budget=3000)

    assert len(code) <= 3000 + 200  # budget plus the small "# ..." markers
    assert code.startswith('"""A long module."""')
    assert "def resolve_redirects" in code and "def helper_120" not in code
    assert "# ... (lines" in code


def test_long_files_fall_back_to_their_start_when_nothing_matches():
    source = long_module()

    assert codemap.relevant_code(source, "zebra giraffe", budget=3000) == source[:3000]


def test_a_long_question_word_matches_its_short_form_in_code():
    terms = {codemap.stem(w) for w in codemap.split_words("What happens to the Authorization header?")}

    assert codemap.relevance(terms, "rebuild_auth", "pass") > codemap.relevance(terms, "rebuild_proxies", "pass")
    assert not codemap.same_word("auth", "aut")  # too short to count as a prefix


def test_a_matching_function_that_does_not_fit_is_cut_not_dropped():
    big = "def encode_files(data):\n" + "    x = 'encode encode encode'\n" * 60
    small = 'def encode_params(data):\n    """Encode the params."""\n' + "    y = 1\n" * 40
    source = '"""Module."""\n\n' + small + "\n" + big + "".join(f"def pad_{n}():\n    pass\n" for n in range(200))

    code = codemap.relevant_code(source, "How are params encoded?", budget=2200)

    assert "def encode_files" in code and "def encode_params" in code
    assert codemap.CUT_MARK in code


def test_short_files_are_sent_whole():
    assert codemap.relevant_code("x = 1\n", "anything") == "x = 1\n"


def test_build_writes_the_map_and_the_image(shop_map, tmp_path):
    saved = json.loads((tmp_path / "map.json").read_text(encoding="utf-8"))

    assert saved["edges"] == shop_map["edges"]
    assert (tmp_path / "map.png").stat().st_size > 0


def test_build_rejects_a_missing_folder(tmp_path):
    with pytest.raises(codemap.CodeMapError, match="Folder not found"):
        codemap.build(str(tmp_path / "missing"))


def test_load_map_explains_how_to_build_one_first(tmp_path):
    with pytest.raises(codemap.CodeMapError, match="build"):
        codemap.load_map(tmp_path / "missing.json")


@pytest.mark.parametrize("plural, singular", [
    ("cookies", "cookie"), ("headers", "header"), ("redirects", "redirect"),
    ("encoding", "encode"), ("proxies", "proxy"), ("certificates", "certificate"),
])
def test_stem_brings_word_forms_together(plural, singular):
    assert codemap.stem(plural) == codemap.stem(singular)


def test_split_words_breaks_camel_case_and_drops_stopwords():
    assert codemap.split_words("How does CookieJar work") == ["cookie", "jar", "work"]


def test_plain_retrieval_ranks_the_best_keyword_match_first(shop_map):
    assert codemap.retrieve("How are discounts applied to prices?", use_graph=False, data=shop_map)[0] == "pricing.py"


def test_graph_retrieval_adds_import_neighbours(shop_map):
    plain = codemap.retrieve("charge a card payment", use_graph=False, data=shop_map)
    with_graph = codemap.retrieve("charge a card payment", use_graph=True, data=shop_map)

    assert plain[0] == "payments/card.py"
    assert with_graph[: len(plain)] == plain
    assert set(with_graph[len(plain):]) == {"cart.py", "pricing.py"}


def test_retrieval_returns_nothing_when_no_word_matches(shop_map):
    assert codemap.retrieve("zebra giraffe", data=shop_map) == []


def test_ask_sends_the_retrieved_code_to_the_model(shop_map, tmp_path, monkeypatch):
    monkeypatch.setattr(codemap, "MAP_PATH", tmp_path / "map.json")
    prompts = []
    monkeypatch.setattr(llm, "ask", lambda prompt, system: prompts.append(prompt) or "It is in pricing.py")

    picked, answer = codemap.ask("How are discounts applied to prices?", use_graph=False)

    assert picked[0] == "pricing.py"
    assert answer == "It is in pricing.py"
    assert "=== FILE pricing.py" in prompts[0] and "def apply_discount" in prompts[0]
