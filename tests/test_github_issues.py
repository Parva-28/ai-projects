import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest
from mcp import Client, types
from mcp.server.mcpserver.exceptions import ToolError

import ask_issues
import github_issues_server as server

API_REQUEST = httpx.Request("GET", "https://api.github.com/repos/psf/requests/issues")


def issue(number, pull_request=False, body="text"):
    item = {"number": number, "title": f"Issue {number}", "labels": [{"name": "bug"}], "comments": 2,
            "reactions": {"total_count": 5}, "created_at": "2026-12-01T10:00:00Z", "body": body,
            "html_url": f"https://github.com/psf/requests/issues/{number}"}
    if pull_request:
        item["pull_request"] = {}
    return item


def test_check_repo_accepts_owner_and_name():
    assert server.check_repo(" psf/requests ") == "psf/requests"


@pytest.mark.parametrize("repo", ["psf", "psf/requests/issues", "../x/y", "a/..", "bad repo/x", "psf/requests?x=1"])
def test_check_repo_rejects_anything_else(repo):
    with pytest.raises(ToolError):
        server.check_repo(repo)


def test_list_issues_drops_pull_requests_and_caps_the_limit(monkeypatch):
    calls = []

    def fake_get(path, params=None):
        calls.append((path, params))
        return [issue(3), issue(2, pull_request=True), issue(1)]

    monkeypatch.setattr(server, "github_get", fake_get)

    result = server.list_issues("psf/requests", limit=500)

    assert [i["number"] for i in result] == [3, 1]
    assert result[0] == {"number": 3, "title": "Issue 3", "labels": ["bug"], "comments": 2, "reactions": 5,
                         "created": "2026-12-01"}
    assert calls[0][0] == "/repos/psf/requests/issues" and calls[0][1]["per_page"] == 100


def test_list_issues_pages_past_a_screen_full_of_pull_requests(monkeypatch):
    pages = {1: [issue(n, pull_request=True) for n in range(200, 100, -1)], 2: [issue(5), issue(4)]}
    monkeypatch.setattr(server, "github_get", lambda path, params=None: pages.get(params["page"], []))

    assert [i["number"] for i in server.list_issues("psf/requests", limit=2)] == [5, 4]


def test_get_issue_shortens_long_bodies(monkeypatch):
    monkeypatch.setattr(server, "github_get", lambda path, params=None: issue(7, body="x" * 9000))

    result = server.get_issue("psf/requests", 7)

    assert len(result["body"]) == server.BODY_CHARS
    assert result["url"].endswith("/issues/7") and result["is_pull_request"] is False


@pytest.mark.parametrize("status, headers, message", [
    (404, {}, "Not found"),
    (403, {"x-ratelimit-remaining": "0"}, "rate limit"),
    (500, {}, "GitHub answered 500"),
])
def test_github_errors_come_back_as_readable_tool_errors(monkeypatch, status, headers, message):
    response = httpx.Response(status, headers=headers, request=API_REQUEST, text="oops")
    monkeypatch.setattr(server.httpx, "get", lambda *args, **kwargs: response)

    with pytest.raises(server.GitHubError, match=message):
        server.github_get("/repos/psf/requests/issues")


def test_the_server_offers_both_tools_and_reports_bad_input_to_the_client():
    async def session():
        async with Client(server.server) as client:  # in-memory: no subprocess, no network
            names = sorted(tool.name for tool in (await client.list_tools()).tools)
            result = await client.call_tool("list_issues", {"repo": "not a repo"})
            return names, result

    names, result = asyncio.run(session())

    assert names == ["get_issue", "list_issues"]
    assert result.is_error and "owner/name" in ask_issues.result_text(result)


def test_result_text_unwraps_lists_and_marks_errors():
    wrapped = types.CallToolResult(content=[], structured_content={"result": [{"number": 1}]})
    failed = types.CallToolResult(content=[types.TextContent(type="text", text="boom")], is_error=True)

    assert json.loads(ask_issues.result_text(wrapped)) == [{"number": 1}]
    assert ask_issues.result_text(failed) == "ERROR: boom"


def test_server_params_pass_the_github_token_only_when_set(monkeypatch):
    monkeypatch.setenv("GITHUB_TOKEN", "test-token")
    assert ask_issues.server_params().env == {"GITHUB_TOKEN": "test-token"}

    monkeypatch.delenv("GITHUB_TOKEN")
    assert ask_issues.server_params().env is None


def test_mcp_tools_are_converted_to_the_chat_api_shape():
    tool = SimpleNamespace(name="get_issue", description="Get one issue", input_schema={"type": "object"})

    assert ask_issues.to_model_tool(tool) == {"type": "function", "function": {
        "name": "get_issue", "description": "Get one issue", "parameters": {"type": "object"}}}


def test_client_loop_routes_tool_calls_through_mcp(make_reply, monkeypatch):
    monkeypatch.setattr(server, "github_get", lambda path, params=None: [issue(9)])
    script = iter([make_reply(calls=[("list_issues", {"repo": "psf/requests"})]), make_reply(content="Fix #9 first.")])
    seen = []

    def scripted_chat(messages, tools):
        seen.append(list(messages))
        return next(script)

    answer = asyncio.run(ask_issues.ask_about_issues("psf/requests", "What first?", chat_fn=scripted_chat,
                                                     params=server.server))

    assert answer == "Fix #9 first."
    assert json.loads(seen[-1][-1]["content"])[0]["number"] == 9
