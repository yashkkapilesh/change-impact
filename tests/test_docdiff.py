from change_impact.docdiff import parse, read_doc

from helpers import EXAMPLES, changes_of

OLD = "# Rules\n\n- **BR-1** Customers can return items within 30 days.\n- BR-2 Gift cards are final.\n"


def test_parse_sections_lines_and_ids():
    s = parse("---\nx: 1\n---\n# A\n## B\n- REQ-1 Must work.\n\n```\ncode REQ-9\n```\n")
    assert len(s) == 1 and s[0].section == "A > B" and s[0].line == 6 and s[0].ids == ["REQ-1"]
    assert s[0].listed


def test_parse_tables_and_paragraph_sentences():
    s = parse("| ID | Rule |\n|---|---|\n| BR-1 | Must ship |\n\nOne thing. Two things.\n")
    texts = [x.text for x in s]
    assert "BR-1 | Must ship" in texts and "One thing." in texts and "Two things." in texts


def test_no_change():
    assert changes_of(OLD, OLD) == []


def test_number_change_is_big():
    (c,) = changes_of(OLD, OLD.replace("30 days", "14 days"))
    assert c.kind == "modified" and c.magnitude >= 0.9 and c.numbers == [("30 days", "14 days")]
    assert c.ids == ["BR-1"]


def test_added_and_removed():
    ch = changes_of(OLD, OLD.replace("- BR-2 Gift cards are final.\n", "- BR-3 New rule.\n"))
    kinds = sorted(c.kind for c in ch)
    assert kinds == ["modified"] or kinds == ["added", "removed"]
    ch = changes_of(OLD, OLD + "- BR-9 Fraud review must happen over $500.\n")
    assert [c.kind for c in ch] == ["added"] and ch[0].magnitude == 0.7


def test_removed_is_full_size():
    ch = changes_of(OLD, OLD.replace("- BR-2 Gift cards are final.\n", ""))
    assert ch[0].kind == "removed" and ch[0].magnitude == 1.0


def test_modal_change():
    a = "- BR-1 Agents should see status.\n"
    (c,) = changes_of(a, a.replace("should", "must"))
    assert c.modal == ("should", "must") and c.magnitude >= 0.8


def test_negation_flip():
    a = "- BR-1 Guests can check out.\n"
    (c,) = changes_of(a, a.replace("can", "cannot"))
    assert c.magnitude >= 0.95


def test_moved_section_is_small():
    a = "# A\n- Rule one must hold.\n# B\n- Other rule must hold.\n"
    b = "# A\n# B\n- Other rule must hold.\n- Rule one must hold.\n"
    ch = changes_of(a, b)
    assert ch and all(c.kind == "moved" and c.magnitude == 0.15 for c in ch)


def test_prose_counts_little():
    a = "Intro written in spring.\n\n- BR-1 Must ship.\n"
    (c,) = changes_of(a, a.replace("spring", "winter"))
    assert c.prose and c.magnitude < 0.3


def test_example_changes():
    ch = changes_of(read_doc(EXAMPLES / "brd-v1.md"), read_doc(EXAMPLES / "brd-v2.md"))
    real = [c for c in ch if not c.prose]
    assert [c.ids[0] for c in real] == ["BR-1", "BR-12", "BR-5", "BR-4", "BR-13", "BR-10"]
    assert [c.cid for c in ch] == [f"C{i}" for i in range(1, len(ch) + 1)]
