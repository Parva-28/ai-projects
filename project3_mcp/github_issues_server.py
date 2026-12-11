"""Project 3 (MCP), part A: an MCP server that gives any AI two read-only GitHub tools.

    list_issues(repo, limit=20)   open issues (not pull requests), newest first
    get_issue(repo, number)       one issue's text, labels, comment count and link

Any MCP client can start this file and talk to it over stdin/stdout: this
folder's ask_issues.py, Claude Desktop, VS Code or Cursor. Nothing here needs an
AI key. Public repos work without a token (GitHub allows 60 requests an hour);
for private repos or a higher limit, set GITHUB_TOKEN to a fine-grained token
with Issues: read-only.

The docstrings and type hints below matter: MCP turns them into the tool
descriptions and input schemas the AI reads.
"""
from __future__ import annotations

import os
import re
from typing import Any

import httpx
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

GITHUB_API = "https://api.github.com"
REPO_PATTERN = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9._-]{1,100}")
MAX_LIMIT = 50
PAGE_SIZE = 100
MAX_PAGES = 5  # busy repos can have many pull requests among the newest items
BODY_CHARS = 3000
HTTP_TIMEOUT = 20

# WARNING keeps the terminal quiet: at INFO every GitHub request would be logged
server = MCPServer("github-issues", instructions="Read-only access to open issues in GitHub repositories.",
                   log_level="WARNING")


class GitHubError(ToolError):
    """A GitHub API problem. As a ToolError, its message reaches the AI instead of a crash."""


def check_repo(repo: str) -> str:
    """Accept only 'owner/name', so the value can't change which API path is called."""
    repo = repo.strip()
    if not REPO_PATTERN.fullmatch(repo) or ".." in repo:
        raise ToolError("repo must look like 'owner/name', for example 'psf/requests'.")
    return repo


def github_get(path: str, params: dict[str, Any] | None = None) -> Any:
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        response = httpx.get(f"{GITHUB_API}{path}", params=params, headers=headers, timeout=HTTP_TIMEOUT)
    except httpx.HTTPError as exc:
        raise GitHubError(f"Could not reach GitHub: {exc}") from exc
    if response.status_code == 404:
        raise GitHubError("Not found. Check the repo name and issue number, or set GITHUB_TOKEN for a private repo.")
    if response.status_code in (403, 429) and response.headers.get("x-ratelimit-remaining") == "0":
        raise GitHubError("GitHub's rate limit is used up (60 requests an hour without a token). "
                          "Wait, or set GITHUB_TOKEN.")
    if response.is_error:
        raise GitHubError(f"GitHub answered {response.status_code}: {response.text[:200]}")
    return response.json()


def issue_summary(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "number": item["number"],
        "title": item["title"],
        "labels": [label["name"] for label in item.get("labels", [])],
        "comments": item.get("comments", 0),
        "reactions": item.get("reactions", {}).get("total_count", 0),
        "created": item.get("created_at", "")[:10],
    }


@server.tool()
def list_issues(repo: str, limit: int = 20) -> list[dict[str, Any]]:
    """List open issues (not pull requests) in a GitHub repo given as 'owner/name', newest first."""
    repo = check_repo(repo)
    limit = max(1, min(int(limit), MAX_LIMIT))
    # GitHub's issues endpoint also returns pull requests: drop them, and page on until there are enough issues
    issues: list[dict[str, Any]] = []
    for page in range(1, MAX_PAGES + 1):
        items = github_get(f"/repos/{repo}/issues", {"state": "open", "sort": "created", "direction": "desc",
                                                     "per_page": PAGE_SIZE, "page": page})
        issues.extend(item for item in items if "pull_request" not in item)
        if len(issues) >= limit or len(items) < PAGE_SIZE:
            break
    return [issue_summary(item) for item in issues[:limit]]


@server.tool()
def get_issue(repo: str, number: int) -> dict[str, Any]:
    """Get one issue's full text (shortened), labels, comment count and link."""
    repo = check_repo(repo)
    item = github_get(f"/repos/{repo}/issues/{int(number)}")
    return {
        **issue_summary(item),
        "body": (item.get("body") or "")[:BODY_CHARS],
        "url": item.get("html_url", ""),
        "is_pull_request": "pull_request" in item,
    }


if __name__ == "__main__":
    server.run()  # stdio: the client starts this file and talks over stdin/stdout, so never print here
