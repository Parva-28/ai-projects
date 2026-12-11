# Project 3 (MCP): connect AI to your GitHub

Your own MCP server exposes two GitHub tools (`list_issues`, `get_issue`). A client starts the server, hands its tools to the model, and asks it to rank which open issues to fix first. The same server works in any MCP client (VS Code, Claude Desktop, Cursor).

## Add

- `github_issues_server.py`: guide section **Part A: your MCP server** (needs no AI key)
- `ask_issues.py`: guide section **Part B: connect the AI**

The `mcp` package installed here is version 2, where the server class is `MCPServer` (older tutorials call it `FastMCP`).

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

- Repo tried:
- Top 3 it picked, and whether I agree:
