import json
import re

from change_impact.badge import badge_url, color_for, message
from change_impact.report import render
from change_impact.report.card import render_svg
from change_impact.report.common import fit_headline, truncate, wrap
from change_impact.report.html import render_html, word_diff
from change_impact.report.text import render_text

from helpers import example_report, item, report_of

EVIL = '<script>alert(1)</script>"&|x'


def evil_report():
    old = f"# {EVIL}\n- BR-1 {EVIL} within 30 days.\n"
    return report_of(old, old.replace("30", "14"), [item(EVIL, EVIL, refs=["BR-1"]),
                                                    item("t", EVIL, kind="test")])


def test_html_is_self_contained_and_strict():
    html = render_html(example_report())
    assert "default-src 'none'" in html and "font-src data:" in html
    assert "<script" not in html
    assert not re.search(r"(src|href)=\"(https?:)?//(?!github\.com)", html)
    assert "data:font/woff2;base64," in html
    assert 'reach <span class="hero">25 of 38</span> items' in html
    assert "prefers-color-scheme:dark" in html and "data-theme=dark" in html


def test_escaping_everywhere():
    r = evil_report()
    assert "<script>alert" not in render_svg(r)
    html = render_html(r)
    assert "<script>alert" not in html and "&lt;script&gt;" in html
    md = render(r, "md")
    assert "<script>" not in md and "\\|x" in md


def test_word_diff_escapes_and_marks():
    out = word_diff("a <b> 30 days", "a <b> 14 days")
    assert out == "a &lt;b&gt; <del>30</del> <ins>14</ins> days"


def test_svg_card_frame():
    svg = render_svg(example_report())
    assert svg.startswith('<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" '
                          'viewBox="0 0 1200 630"')
    assert '<rect width="1200" height="630"' in svg and "github.com/yashkkapilesh/change-impact" in svg
    assert "<image" not in svg and "http" not in svg.replace("http://www.w3.org/2000/svg", "")


def test_text_fitting_helpers():
    assert truncate("a  b   c", 10) == "a b c"
    assert truncate("abcdefghij", 5) == "abcd…"
    assert wrap("one two three four five", 9, 2) == ["one two", "three fo…"]
    size, lines = fit_headline("items reached by 6 requirement changes", 488, (52, 48, 44), 2)
    assert len(lines) <= 2 and size in (52, 48, 44)


def test_terminal_fits_80_columns_and_no_color():
    out = render_text(example_report())
    assert "\033[" not in out
    assert max(len(line) for line in out.splitlines()) <= 80
    assert "\033[1m" in render_text(example_report(), color=True)


def test_json_shape():
    d = json.loads(render(example_report(), "json"))
    assert d["counts"]["reached"] == 25 and d["blast_radius"] == 40
    assert d["impacts"][0]["links"][0]["evidence"]


def test_badge():
    r = example_report()
    assert message(r) == "25 of 38 items · blast 40" and color_for(r) == "orange"
    assert badge_url(r).startswith("https://img.shields.io/badge/change%20impact-")
