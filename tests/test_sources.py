import json
import sqlite3

import pytest

from change_impact.sources import (
    SourceError,
    load_endpoints,
    load_stories,
    load_trace,
    parse_yaml,
    scan_tests,
)

from helpers import EXAMPLES, write


def test_jira_csv_aliases(tmp_path):
    p = write(tmp_path, "j.csv", "Issue key,Summary,Description,Labels,Labels\n"
                                 "A-1,Do it,covers BR-4,x,y\nA-1,dup,,,\n")
    w: list[str] = []
    items = load_stories(p, w)
    assert len(items) == 1 and items[0].refs == ["BR-4"] and "x y" in items[0].text
    assert any("duplicate" in x for x in w)


def test_linear_csv(tmp_path):
    p = write(tmp_path, "l.csv", "ID,Title,Description,Status\nENG-7,Refunds,,Todo\n")
    (it,) = load_stories(p, [])
    assert it.key == "ENG-7" and it.status == "Todo"


def test_csv_without_columns(tmp_path):
    with pytest.raises(SourceError):
        load_stories(write(tmp_path, "x.csv", "foo,bar\n1,2\n"), [])


def test_gherkin_scenarios_and_tags(tmp_path):
    write(tmp_path, "f/a.feature", "@BR-2\nFeature: F\n  @REQ-1\n  Scenario: Works\n"
                                   "    Given a thing\n    Then 30 days pass\n")
    (it,) = scan_tests(tmp_path, [])
    assert it.title == "Works" and set(it.refs) == {"REQ-1", "BR-2"} and "30 days" in it.text


def test_code_tests_many_languages(tmp_path):
    write(tmp_path, "tests/test_a.py", "def test_refund_window():\n    pass\n")
    write(tmp_path, "src/a.spec.ts", "describe('x', () => {\n  it('shows status', () => {})\n})\n")
    write(tmp_path, "src/ATest.java", "class AT {\n  @Test\n  void refundsCard() {}\n}\n")
    write(tmp_path, "pkg/a_test.go", "func TestLabel(t *testing.T) {}\n")
    titles = {i.title for i in scan_tests(tmp_path, [])}
    assert titles == {"test_refund_window", "shows status", "refundsCard", "TestLabel"}


def test_example_tests_count():
    assert len(scan_tests(EXAMPLES / "tests", [])) == 13


def test_yaml_subset():
    doc = parse_yaml("a:\n  b: 'x'\n  c: [1, 2]\n  d:\n    - name: n\n      in: q\n  e: |\n"
                     "    line one\n    line two\n# c\nf: 3\n")
    assert doc == {"a": {"b": "x", "c": [1, 2], "d": [{"name": "n", "in": "q"}],
                         "e": "line one\nline two"}, "f": "3"}


def test_openapi_yaml_example():
    items = load_endpoints(EXAMPLES / "openapi.yaml", [])
    keys = [i.key for i in items]
    assert "POST /refunds" in keys and len(items) == 9
    refund = next(i for i in items if i.key == "POST /refunds")
    assert "paymentMethod" in refund.text


def test_openapi_json(tmp_path):
    p = write(tmp_path, "o.json", json.dumps({"paths": {"/x": {"get": {"summary": "S BR-1"},
                                                                "parameters": []}}}))
    (it,) = load_endpoints(p, [])
    assert it.key == "GET /x" and it.refs == ["BR-1"]


def test_route_scan(tmp_path):
    write(tmp_path, "app.js", "app.post('/refunds', h)\n")
    write(tmp_path, "api.py", "@app.route('/labels', methods=['GET', 'POST'])\n"
                              "@router.delete(\"/r/{id}\")\n")
    write(tmp_path, "C.java", "@GetMapping(\"/status\")\n")
    keys = {i.key for i in load_endpoints(tmp_path, [])}
    assert keys == {"POST /refunds", "GET /labels", "POST /labels", "DELETE /r/{id}",
                    "GET /status"}


def test_not_openapi(tmp_path):
    with pytest.raises(SourceError):
        load_endpoints(write(tmp_path, "o.json", "{\"a\": 1}"), [])


def test_trace_db(tmp_path):
    db = tmp_path / "t.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE edges(src TEXT, dst TEXT, method TEXT, confidence REAL, "
                "evidence TEXT)")
    con.execute("INSERT INTO edges VALUES ('BR-1','RET-9','id',0.7,'')")
    con.commit()
    con.close()
    assert load_trace(db, []) == [("BR-1", "RET-9", 0.7)]
    with pytest.raises(SourceError):
        load_trace(write(tmp_path, "x.db", "not sqlite"), [])
