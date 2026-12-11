# Project 3 (MCP): connect AI to your GitHub

Your own MCP server exposes two GitHub tools (`list_issues`, `get_issue`). A client starts the server, hands its tools to the model, and asks it to rank which open issues to fix first. The same server works in any MCP client (VS Code, Claude Desktop, Cursor).

## Files

- `github_issues_server.py` (Part A, needs no AI key): the MCP server. Its docstrings and type hints become the tool descriptions and input schemas the AI reads. It only accepts repos written as `owner/name`, and problems (bad repo, 404, rate limit) come back to the AI as readable tool errors.
- `ask_issues.py` (Part B): starts the server, lists its tools, offers them to the model and passes each tool call through MCP.

The `mcp` package installed here is version 2, where the server class is `MCPServer` (older tutorials call it `FastMCP`).
MCP starts the server with only a few safe environment variables, so `ask_issues.py` passes `GITHUB_TOKEN` on explicitly when it is set.

## Run (from the `ai-projects` folder)

```powershell
python project3_mcp/ask_issues.py psf/requests
python project3_mcp/ask_issues.py your-name/your-repo "Which issue should a beginner pick?"
```

Public repos work without a token (GitHub allows 60 requests an hour). For private repos or more requests, make a fine-grained token with **Issues: read-only** and set it:

```powershell
setx GITHUB_TOKEN "your-token"
```

## Optional Part C: GitHub's official MCP server

The guide's **Part C** shows a `.vscode/mcp.json` that points VS Code + Copilot (Agent mode) at GitHub's hosted MCP server, with no code.

## My notes

- Repo tried: `psf/requests`, no GitHub token (model `gemini-3.5-flash-lite`, 11 Dec 2026). The model called
  `list_issues` once, then `get_issue` on three issues before answering.
- Top 3 it picked, and whether I agree: all three are real, open issues (checked on GitHub):
  1. #7652, `files=` with a `NamedTemporaryFile` raises TypeError on Python 3.12+ (a regression in 2.34)
  2. #7651, `parse_dict_header` doesn't strip spaces around `=`, breaking digest auth
  3. #7658, SIGSEGV under concurrent use with `verify=True` on 2.34.2
  Whether I agree:
