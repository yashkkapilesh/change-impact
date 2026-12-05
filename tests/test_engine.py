from change_impact.engine import rating_of, ring_of

from helpers import example_report, item, report_of

OLD = "- BR-1 Customers can return items within 30 days of delivery.\n- BR-2 Labels are emailed.\n"
NEW = OLD.replace("30 days", "14 days")


def test_rings_and_ratings():
    assert [ring_of(s) for s in (0.9, 0.5, 0.3, 0.12, 0.05)] == [1, 1, 2, 3, 0]
    assert [rating_of(b) for b in (0, 9, 10, 30, 80)] == \
        ["contained", "contained", "moderate", "wide", "severe"]


def test_id_link_is_full_strength():
    r = report_of(OLD, NEW, [item("S-1", "Something else", refs=["BR-1"])])
    (imp,) = r.impacts
    assert imp.links[0].method == "id" and imp.ring == 1 and imp.score == 0.9


def test_stale_value_link():
    r = report_of(OLD, NEW, [item("S-2", "Enforce the 30-day window")])
    (imp,) = r.impacts
    assert imp.stale == ["30 days"] and imp.links[0].method == "value"


def test_lexical_link_and_unrelated_item():
    r = report_of(OLD, NEW, [item("S-3", "Customers return items after delivery"),
                             item("S-4", "Gift wrap at checkout")])
    assert [i.item.key for i in r.impacts] == ["S-3"]
    assert r.impacts[0].links[0].method == "lexical"


def test_via_story_link():
    r = report_of(OLD, NEW, [item("S-1", "x", refs=["BR-1"]),
                             item("t1", "checks it", kind="test", refs=["S-1"])])
    t = next(i for i in r.impacts if i.item.kind == "test")
    assert t.links[0].method == "via-story" and abs(t.links[0].strength - 0.8) < 1e-9


def test_trace_edges():
    r = report_of(OLD, NEW, [item("S-9", "unrelated words")], trace=[("BR-1", "S-9", 0.6)])
    assert r.impacts[0].links[0].method == "trace"


def test_orphans_and_title():
    r = report_of(OLD, OLD + "- BR-3 Fraud review over $500 must happen.\n",
                  [item("S-4", "Gift wrap at checkout")])
    assert len(r.orphans) == 1
    assert r.title == "1 requirement change reaches nothing mapped yet"
    assert "nothing mapped" in r.context


def test_no_changes():
    r = report_of(OLD, OLD, [item("S-1", "x", refs=["BR-1"])])
    assert r.impacts == [] and r.blast == 0 and r.title.startswith("No requirement changed")


def test_deterministic():
    a, b = example_report(), example_report()
    assert [(i.item.key, i.score) for i in a.impacts] == [(i.item.key, i.score) for i in b.impacts]


def test_example_finding():
    r = example_report()
    assert r.title == "6 requirement changes reach 25 of 38 items"
    assert r.blast == 40 and r.rating == "wide" and r.stale_count == 7
    keys = {i.item.key for i in r.impacts}
    assert {"RET-102", "RET-110", "RET-111", "POST /refunds"} <= keys
    assert "RET-152" not in keys  # gift wrap is untouched
