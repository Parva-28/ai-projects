import json
from datetime import date

import pytest

import internship_agent as agent

TODAY = date(2026, 12, 11)


@pytest.fixture(autouse=True)
def temp_csv(tmp_path, monkeypatch):
    path = tmp_path / "internships.csv"
    monkeypatch.setattr(agent, "CSV_PATH", path)
    return path


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    monkeypatch.setattr(agent, "today", lambda: TODAY)


ROW = {"company": "Example Labs", "role": "ML Intern", "last_date": "31 January 2027",
       "link": "https://example.com/jobs/1"}


@pytest.mark.parametrize("text, expected", [
    ("31 January 2026", date(2026, 1, 31)),
    ("December 15, 2026", date(2026, 12, 15)),
    ("15th Dec, 2026", date(2026, 12, 15)),
    ("2026-12-15", date(2026, 12, 15)),
    ("Rolling basis", None),
])
def test_parse_last_date_reads_common_written_dates(text, expected):
    assert agent.parse_last_date(text) == expected


def test_save_internship_refuses_a_deadline_that_has_passed(temp_csv):
    result = agent.save_internship(**{**ROW, "last_date": "31 January 2026"})

    assert result.startswith("ERROR") and "has passed" in result
    assert not temp_csv.exists()


def test_save_internship_keeps_today_and_dates_it_cannot_read(temp_csv):
    assert agent.save_internship(**{**ROW, "last_date": "11 December 2026"}).startswith("saved")
    assert agent.save_internship(**{**ROW, "role": "Other", "last_date": "Rolling basis"}).startswith("saved")


def test_the_model_is_told_todays_date(make_reply):
    seen = []

    def scripted_chat(messages, tools):
        seen.append(messages[0]["content"])
        return make_reply(content="done")

    agent.run_agent("x", chat_fn=scripted_chat)

    assert "11 December 2026" in seen[0]


def test_save_internship_writes_the_header_once_and_skips_duplicates(temp_csv):
    agent.save_internship(**ROW)
    agent.save_internship(**{**ROW, "role": "Data Intern"})
    result = agent.save_internship(**ROW)

    assert result.startswith("already saved")
    assert [row["role"] for row in agent.read_saved()] == ["ML Intern", "Data Intern"]
    assert temp_csv.read_text(encoding="utf-8-sig").count("company,role,last_date,link") == 1


def test_save_internship_neutralises_spreadsheet_formulas_and_control_characters():
    agent.save_internship(**{**ROW, "company": '=HYPERLINK("http://evil")', "role": "ML\x1b[31m Intern"})

    saved = agent.read_saved()[0]
    assert saved["company"] == '\'=HYPERLINK("http://evil")'
    assert saved["role"] == "ML [31m Intern"


def test_save_internship_rejects_links_that_are_not_web_addresses(temp_csv):
    assert agent.save_internship(**{**ROW, "link": "javascript:alert(1)"}).startswith("ERROR")
    assert not temp_csv.exists()


def test_save_internship_requires_every_field(temp_csv):
    assert agent.save_internship(**{**ROW, "last_date": "  "}).startswith("ERROR")
    assert not temp_csv.exists()


@pytest.mark.parametrize("url", [
    "file:///C:/Windows/win.ini", "ftp://example.com/x", "http://localhost:8000/",
    "http://127.0.0.1/", "http://192.168.1.10/admin", "http://169.254.169.254/latest/meta-data",
])
def test_only_public_web_addresses_are_allowed(url):
    assert not agent.is_public_http_url(url)


def test_a_public_address_is_allowed(monkeypatch):
    monkeypatch.setattr(agent.socket, "getaddrinfo", lambda host, port: [(2, 1, 6, "", ("93.184.215.14", 0))])

    assert agent.is_public_http_url("https://example.com/jobs")


def test_web_search_skips_relative_links_and_tries_the_next_engine(monkeypatch):
    answers = {
        "duckduckgo": RuntimeError("No results found."),
        "mojeek": [{"title": "Redirect", "href": "/go/v1/abc", "body": "x"}],
        "yahoo": [{"title": "Real", "href": "https://example.com/jobs", "body": "Apply by 1 Feb"}],
    }

    class FakeSearch:
        def text(self, query, max_results, backend):
            answer = answers.get(backend, [])
            if isinstance(answer, Exception):
                raise answer
            return answer

    monkeypatch.setattr(agent, "DDGS", FakeSearch)

    assert json.loads(agent.web_search("ml internships")) == [
        {"title": "Real", "url": "https://example.com/jobs", "snippet": "Apply by 1 Feb"}]


def test_web_search_explains_when_every_engine_fails(monkeypatch):
    class NoResults:
        def text(self, query, max_results, backend):
            return []

    monkeypatch.setattr(agent, "DDGS", NoResults)

    result = json.loads(agent.web_search("anything"))

    assert "rate-limiting" in result["error"] and len(result["details"]) == len(agent.SEARCH_BACKENDS)


def test_read_page_reads_only_the_start_of_a_huge_page(monkeypatch):
    import httpx

    page = "<html><body><p>" + "deadline " * 200_000 + "</p></body></html>"
    transport = httpx.MockTransport(
        lambda request: httpx.Response(200, headers={"content-type": "text/html"}, text=page))
    real_client = httpx.Client
    monkeypatch.setattr(agent, "is_public_http_url", lambda url: True)
    monkeypatch.setattr(agent, "MAX_PAGE_BYTES", 500)
    monkeypatch.setattr(agent.httpx, "Client", lambda **kwargs: real_client(transport=transport, **kwargs))

    text = agent.read_page("https://example.com/jobs")

    assert text.startswith("deadline") and len(text) < 500


def test_read_page_refuses_private_addresses_without_fetching():
    assert agent.read_page("http://127.0.0.1:8080/").startswith("ERROR")


def test_run_tool_rejects_unknown_tools_and_missing_arguments():
    assert agent.run_tool("delete_files", "{}").startswith("ERROR: unknown tool")
    assert agent.run_tool("save_internship", "not json").startswith("ERROR: missing")


def test_run_tool_passes_only_declared_parameters(temp_csv, tmp_path):
    sneaky = {**ROW, "csv_path": str(tmp_path / "elsewhere.csv")}

    assert agent.run_tool("save_internship", json.dumps(sneaky)).startswith("saved")
    assert temp_csv.exists() and not (tmp_path / "elsewhere.csv").exists()


def test_run_tool_turns_a_crash_into_an_error_for_the_model(monkeypatch):
    def broken(url):
        raise TimeoutError("site too slow")

    monkeypatch.setitem(agent.TOOLS, "read_page", agent.Tool("read_page", "d", {"url": "u"}, broken))

    assert agent.run_tool("read_page", json.dumps({"url": "https://example.com"})) == \
        "ERROR: TimeoutError: site too slow"


def test_agent_loop_runs_tools_and_feeds_results_back_until_finish(make_reply, monkeypatch):
    monkeypatch.setitem(agent.TOOLS, "web_search", agent.Tool(
        "web_search", "d", {"query": "q"}, lambda query: json.dumps([{"url": ROW["link"]}])))
    script = iter([
        make_reply(calls=[("web_search", {"query": "ml internships"})]),
        make_reply(calls=[("save_internship", ROW)]),
        make_reply(calls=[("finish", {"summary": "saved 1"})]),
    ])
    seen = []

    def scripted_chat(messages, tools):
        seen.append(list(messages))
        return next(script)

    summary = agent.run_agent("find internships", chat_fn=scripted_chat)

    assert summary == "saved 1"
    assert [row["company"] for row in agent.read_saved()] == ["Example Labs"]
    tool_messages = [m for m in seen[-1] if m["role"] == "tool"]
    assert [m["tool_call_id"] for m in tool_messages] == ["call_0", "call_0"]
    assert ROW["link"] in tool_messages[0]["content"]


def test_agent_stops_after_max_steps(make_reply, monkeypatch):
    monkeypatch.setitem(agent.TOOLS, "web_search", agent.Tool("web_search", "d", {"query": "q"}, lambda query: "[]"))

    result = agent.run_agent("x", chat_fn=lambda messages, tools: make_reply(calls=[("web_search", {"query": "a"})]),
                             max_steps=2)

    assert result == "Stopped after 2 steps without calling finish."


def test_agent_returns_text_when_the_model_answers_without_tools(make_reply):
    assert agent.run_agent("x", chat_fn=lambda messages, tools: make_reply(content="No luck.")) == "No luck."
