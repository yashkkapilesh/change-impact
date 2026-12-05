"""Self-contained HTML report (no JavaScript, strict CSP, light and dark).

Layout: a lime field holding the finding, the key figures and the seismic ripple map on a sheet
of white paper; then, on white, what changed (word-level diff), what it reaches by ring, the
items that still quote a replaced value, changes nothing covers, the method and the footer.
"""

from __future__ import annotations

from difflib import SequenceMatcher
from html import escape

from .. import __version__
from ..badge import badge_markdown
from ..models import KIND_LABEL, KIND_ONE, KINDS, RING_LABEL, Change, Impact, Report
from .common import (
    BAND_1,
    BAND_2,
    BAND_3,
    FIELD_INK_2,
    FIELD_RULE,
    LIME,
    LIME_DEEP,
    MONO,
    REPO,
    SANS,
    STALE,
    TOOL,
    figures,
    font_face_css,
    plural,
    real_changes,
    short_key,
)
from .presentation import enhance_report
from .ripple import ripple

CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:; font-src data:"
R = 165
SIDE = 165
FONT = 15
VB_W = 2 * R + 2 * SIDE + 40
VB_H = 2 * R + 96

LIGHT = {
    "paper": "#FFFFFF", "ink": "#111111", "ink-2": "#555555", "rule": "#E4E4E4",
    "field": LIME, "field-ink": "#111111", "field-ink-2": FIELD_INK_2, "field-rule": FIELD_RULE,
    "sheet": "#FFFFFF", "shadow": "#4D7D0A", "b1": BAND_1, "b2": BAND_2, "b3": BAND_3,
    "iso": LIME, "lime-text": LIME_DEEP, "stale": STALE, "ins": "#E3F1CC", "del": "#FBE3E1",
    "track": "#EEF1EA", "focus": "#111111", "panel": "#F8FAF5",
}
DARK = {
    "paper": "#121212", "ink": "#F2F2F2", "ink-2": "#B8B8B8", "rule": "#2E2E2E",
    "field": "#365A08", "field-ink": "#F2F2F2", "field-ink-2": "#D5E6BC", "field-rule": "#557F1E",
    "sheet": "#151812", "shadow": "#203605", "b1": "#283D14", "b2": "#1F2D13", "b3": "#191F13",
    "iso": "#84CC16", "lime-text": "#A3E635", "stale": "#FF6B5E", "ins": "#2A3D12",
    "del": "#4A1D1A", "track": "#26291F", "focus": "#F2F2F2", "panel": "#1A1A1A",
}


def e(text: object) -> str:
    return escape(str(text), quote=True)


def _vars(tokens: dict[str, str]) -> str:
    return ";".join(f"--{k}:{v}" for k, v in tokens.items())


def _css() -> str:
    dark = _vars(DARK)
    return font_face_css() + f"""
:root{{{_vars(LIGHT)};color-scheme:light}}
@media (prefers-color-scheme:dark){{:root:not([data-theme=light]){{{dark};color-scheme:dark}}}}
:root[data-theme=dark]{{{dark};color-scheme:dark}}
*,*::before,*::after{{box-sizing:border-box}}
html{{-webkit-text-size-adjust:100%;text-size-adjust:100%}}
body{{margin:0;background:var(--paper);color:var(--ink);font:400 16px/1.55 {SANS};
-webkit-font-smoothing:antialiased}}
a{{color:inherit;text-underline-offset:3px;text-decoration-thickness:1px}}
a:focus-visible{{outline:2px solid var(--focus);outline-offset:2px;border-radius:2px}}
.mono,code{{font-family:{MONO};font-size:13px}}
.wrap{{width:min(1120px,100% - 2*max(5vw,16px));margin-inline:auto}}
.skip{{position:absolute;left:-9999px}}.skip:focus{{left:16px;top:16px;background:var(--paper);
padding:8px 12px;z-index:9}}
h1,h2,h3{{margin:0}}
h2{{font-size:24px;line-height:1.25;letter-spacing:-.01em;font-weight:700}}
h3{{font-size:16px;line-height:1.4;font-weight:700}}
p{{margin:0}}
.small{{font-size:13px;line-height:1.5;color:var(--ink-2)}}
.num{{font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap}}

/* The field: finding, figures and the ripple map on paper. */
.band{{background:var(--field);color:var(--field-ink);padding:48px 0 56px;overflow:hidden}}
.lede{{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,640px);gap:32px 56px;
align-items:start;grid-template-areas:"text map" "figs map"}}
.lede .text{{grid-area:text;min-width:0}}
.lede .figs{{grid-area:figs;min-width:0;align-self:end}}
.lede .map{{grid-area:map;min-width:0}}
.meta{{font-size:13px;color:var(--field-ink-2);overflow-wrap:anywhere}}
.meta .mono{{font-size:13px}}
h1{{font-size:52px;line-height:1.05;letter-spacing:-.02em;font-weight:800;margin:12px 0 20px;
max-width:12ch;text-wrap:balance}}
h1 .hero{{white-space:nowrap;font-weight:900}}
.context{{max-width:52ch}}
.figs{{display:grid;grid-template-columns:1fr 1fr;gap:0 32px;margin:0;padding:0}}
.figs div{{display:flex;flex-direction:column-reverse;justify-content:flex-end;padding:14px 0 18px;
border-top:1px solid var(--field-rule);min-width:0}}
.figs dd{{margin:0;font-size:48px;line-height:1;font-weight:800;letter-spacing:-.02em;
font-variant-numeric:tabular-nums}}
.figs dt{{font-size:13px;color:var(--field-ink-2);margin-top:8px}}
figure{{margin:0}}
.map svg{{display:block;width:100%;height:auto;font-family:{SANS};background:var(--sheet);
box-shadow:8px 8px 0 var(--shadow)}}
.map figcaption{{margin-top:20px;font-size:13px;color:var(--field-ink-2);max-width:66ch}}
.legend{{display:flex;flex-wrap:wrap;gap:4px 16px;margin-top:20px;font-size:13px;
color:var(--field-ink)}}
.legend span{{display:inline-flex;align-items:center;gap:6px}}
.legend svg{{width:14px;height:14px;background:none;box-shadow:none;flex:none}}
.b1{{fill:var(--b1)}}.b2{{fill:var(--b2)}}.b3{{fill:var(--b3)}}
.iso{{stroke:var(--iso);stroke-width:2;fill:none}}
.wave{{stroke:var(--iso);stroke-opacity:.45;stroke-width:1;fill:none}}
.sector{{stroke:var(--ink-2);stroke-width:1;stroke-dasharray:3 4}}
.epi{{fill:var(--iso)}}
.epin{{fill:#111111;font-weight:900}}.epil{{fill:#111111;font-weight:600}}
.ringl{{fill:var(--lime-text);font-weight:600;paint-order:stroke;stroke:var(--sheet);
stroke-width:4px;stroke-linejoin:round}}
.seclab{{fill:var(--ink);font-weight:700}}.secsub{{fill:var(--ink-2)}}
.m1{{fill:var(--ink);stroke:var(--sheet);stroke-width:1.5}}
.m2{{fill:var(--sheet);stroke:var(--ink);stroke-width:2}}
.m3{{fill:var(--sheet);stroke:var(--ink-2);stroke-width:1.5}}
.stale{{fill:none;stroke:var(--stale);stroke-width:2.5}}
.lead{{stroke:var(--ink-2);stroke-width:1;fill:none}}
.call{{fill:var(--ink);font-weight:600}}.calls{{fill:var(--ink-2)}}
.empty{{fill:var(--ink-2);font-style:italic}}
.legend .lg-ink{{fill:var(--field-ink)}}.legend .lg-open{{fill:none;stroke:var(--field-ink);stroke-width:2}}
.legend .lg-stale{{fill:none;stroke:var(--stale);stroke-width:2.5}}

/* Details on white. */
main section{{padding:72px 0 0}}
.lead-in{{max-width:70ch;margin-top:8px;color:var(--ink-2)}}
.changes{{list-style:none;margin:24px 0 0;padding:0}}
.changes li{{display:grid;grid-template-columns:120px minmax(0,1fr) 150px;gap:4px 32px;
padding:18px 0 20px;border-top:1px solid var(--rule)}}
.changes li:last-child{{border-bottom:1px solid var(--rule)}}
.changes .where{{min-width:0}}
.changes .where b{{display:block;font-size:16px;font-weight:700}}
.changes .where .mono{{color:var(--ink-2);overflow-wrap:anywhere}}
.changes .what{{min-width:0;max-width:72ch}}
.changes .sec{{font-size:13px;color:var(--ink-2);margin-bottom:4px}}
.changes .why{{font-size:13px;color:var(--ink-2);margin-top:6px}}
.changes .size{{text-align:right;font-size:13px;color:var(--ink-2)}}
.changes .size b{{display:block;font-size:24px;line-height:1.1;color:var(--ink);font-weight:800;
font-variant-numeric:tabular-nums}}
.changes.quiet li{{grid-template-columns:120px minmax(0,1fr)}}
del{{background:var(--del);text-decoration:line-through;text-decoration-thickness:1px}}
ins{{background:var(--ins);text-decoration:none;box-shadow:inset 0 -2px 0 var(--iso)}}
.scroll{{overflow-x:auto;margin-top:24px}}
table{{border-collapse:collapse;width:100%;font-size:13px;line-height:1.45}}
th,td{{text-align:left;padding:10px 16px 10px 0;border-bottom:1px solid var(--rule);
vertical-align:top}}
th{{font-weight:600;color:var(--ink-2);border-bottom-color:var(--ink)}}
tr.ring-start td{{border-top:1px solid var(--ink)}}
td.item{{min-width:220px}}
td.item b{{display:block;font-size:16px;font-weight:600;line-height:1.35}}
td.item .mono{{color:var(--ink-2);overflow-wrap:anywhere}}
td.why{{min-width:220px;max-width:48ch}}
td.why .ev{{display:block;color:var(--ink-2)}}
td.score{{font-size:16px;font-weight:700}}
.meter{{display:inline-block;width:64px;height:8px;background:var(--track);vertical-align:middle;
margin-left:10px;position:relative}}
.meter i{{position:absolute;left:0;top:0;bottom:0;background:var(--iso)}}
.ring-name{{font-weight:600}}
.stale-tag{{color:var(--stale);font-weight:600}}
.fixes{{list-style:none;margin:24px 0 0;padding:0;display:grid;gap:0 48px;
grid-template-columns:repeat(auto-fit,minmax(min(100%,440px),1fr))}}
.fixes li{{padding:16px 0 20px;border-top:1px solid var(--rule);min-width:0}}
.fixes p{{margin-top:4px;color:var(--ink-2);max-width:62ch}}
.fixes .mono{{color:var(--ink-2)}}
.calm{{margin-top:16px;max-width:70ch;color:var(--ink-2)}}
.calm .mono{{overflow-wrap:anywhere}}
.method{{margin:24px 0 0;display:grid;grid-template-columns:minmax(0,220px) minmax(0,1fr);
gap:0 32px;max-width:960px}}
.method dt,.method dd{{padding:12px 0;border-top:1px solid var(--rule);margin:0}}
.method dt{{font-weight:600}}
.method dd{{color:var(--ink-2);max-width:70ch}}
.snippet{{display:block;margin-top:16px;padding:12px 16px;background:var(--panel);
border:1px solid var(--rule);overflow-x:auto;white-space:pre;font-size:13px}}
.warn{{margin-top:16px;padding-left:20px;color:var(--ink-2);font-size:13px}}
.commentary{{max-width:70ch;margin-top:16px;white-space:pre-wrap}}
footer{{margin-top:96px;padding:24px 0 48px;border-top:1px solid var(--rule)}}
.lockup{{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:13px;align-items:baseline}}
.lockup b{{font-weight:700}}
.lockup a{{color:var(--ink-2)}}
footer .small{{margin-top:8px;max-width:70ch}}

@media (max-width:1040px){{
.lede{{grid-template-columns:minmax(0,1fr);grid-template-areas:"text" "map" "figs"}}
.lede .map{{max-width:640px}}
}}
@media (max-width:640px){{
.band{{padding:32px 0 40px}}
h1{{font-size:40px}}
.figs dd{{font-size:40px}}
.figs{{gap:0 24px}}
.changes li{{grid-template-columns:minmax(0,1fr) auto;grid-template-areas:"where size" "what what"}}
.changes.quiet li{{grid-template-columns:minmax(0,1fr);grid-template-areas:"where" "what"}}
.changes .where{{grid-area:where}}.changes .what{{grid-area:what}}.changes .size{{grid-area:size}}
.method{{grid-template-columns:minmax(0,1fr)}}
.method dd{{border-top:0;padding-top:0}}
main section{{padding-top:56px}}
}}
@media (prefers-reduced-motion:reduce){{*{{scroll-behavior:auto}}}}
"""


def _title_html(report: Report) -> str:
    title, hero = report.title, report.hero
    if hero and hero in title:
        i = title.index(hero)
        return (e(title[:i]) + f'<span class="hero">{e(hero)}</span>'
                + e(title[i + len(hero):]))
    return e(title)


def _meta(report: Report) -> str:
    srcs = []
    for key in ("stories", "tests", "api", "trace"):
        for s in report.sources.get(key, []):
            srcs.append(f'<span class="mono">{e(s)}</span>')
    mapped = f" against {', '.join(srcs)}" if srcs else ""
    return (f'<span class="mono">{e(report.old_path)}</span> to '
            f'<span class="mono">{e(report.new_path)}</span>{mapped}')


def _figures(report: Report) -> str:
    return '<dl class="figs">' + "".join(
        f"<div><dt>{e(label)}</dt><dd>{e(value)}</dd></div>"
        for value, label in figures(report)) + "</dl>"


def _legend() -> str:
    def sw(shape: str) -> str:
        return f'<svg viewBox="0 0 14 14" aria-hidden="true">{shape}</svg>'

    items = [
        (sw('<circle class="lg-ink" cx="7" cy="7" r="5.5"/>'), "story"),
        (sw('<rect class="lg-ink" x="2" y="2" width="10" height="10"/>'), "test"),
        (sw('<path class="lg-ink" d="M7 0.5L13.5 7L7 13.5L0.5 7Z"/>'), "endpoint"),
        (sw('<circle class="lg-open" cx="7" cy="7" r="5"/>'), "open marks: likely or possible"),
        (sw('<circle class="lg-stale" cx="7" cy="7" r="5"/>'), "red ring: still quotes an old value"),
    ]
    return '<div class="legend">' + "".join(f"<span>{s}{e(t)}</span>" for s, t in items) + \
        "</div>"


def _map(report: Report) -> str:
    cx, cy = VB_W / 2, R + 44
    svg = ripple(report, cx, cy, R, font=FONT, side_w=SIDE, callouts=8, dot=6.5)
    rings = "; ".join(f"{RING_LABEL[r]}: {len(report.by_ring(r))}" for r in (1, 2, 3))
    label = (f"Ripple map: {len(real_changes(report))} changes at the centre, "
             f"{len(report.impacts)} affected items on rings by impact ({rings}).")
    strongest = report.impacts[0] if report.impacts else None
    if strongest is not None:
        cap = (f"The closer to the centre, the harder the change hits. {short_key(strongest.item)} "
               f"takes the strongest hit ({strongest.points} out of 100).")
    else:
        cap = "Nothing mapped sits inside the rings: the change set reaches no story, test or endpoint."
    return (f'<figure class="map"><svg viewBox="0 0 {VB_W:.0f} {VB_H:.0f}" role="img" '
            f'aria-label="{e(label)}" font-size="{FONT}">{svg}</svg>'
            f"{_legend()}<figcaption>{e(cap)}</figcaption></figure>")


def word_diff(old: str, new: str) -> str:
    """Word-level diff as HTML: removed words in <del>, added words in <ins>. Escaped."""
    a, b = old.split(), new.split()
    out: list[str] = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            out.append(e(" ".join(a[i1:i2])))
            continue
        if i2 > i1:
            out.append(f"<del>{e(' '.join(a[i1:i2]))}</del>")
        if j2 > j1:
            out.append(f"<ins>{e(' '.join(b[j1:j2]))}</ins>")
    return " ".join(out)


KIND_WORD = {"added": "Added", "removed": "Removed", "modified": "Changed", "moved": "Moved"}


def _change_row(c: Change, report: Report) -> str:
    if c.kind == "modified":
        body = word_diff(c.old, c.new)
    elif c.kind == "removed":
        body = f"<del>{e(c.old)}</del>"
    elif c.kind == "added":
        body = f"<ins>{e(c.new)}</ins>"
    else:
        body = e(c.new)
    path = report.new_path if c.new_line else report.old_path
    ref = f"{path}:{c.line}"
    reach = plural(c.reach, "item", "items")
    sec = f'<p class="sec">{e(c.section)}</p>' if c.section else ""
    return (f'<li><div class="where"><b>{KIND_WORD[c.kind]}</b>'
            f'<span class="mono">{e(ref)}</span></div>'
            f'<div class="what">{sec}<p>{body}</p><p class="why">{e("; ".join(c.reasons))}</p>'
            f'</div><div class="size"><b>{round(c.magnitude * 100)}</b>change size, '
            f"reaches {reach}</div></li>")


def _changes(report: Report) -> str:
    main = [c for c in report.changes if not c.prose and c.kind != "moved"]
    quiet = [c for c in report.changes if c.prose or c.kind == "moved"]
    html = '<ol class="changes">' + "".join(_change_row(c, report) for c in main) + "</ol>"
    if quiet:
        rows = "".join(
            f'<li><div class="where"><b>{KIND_WORD[c.kind]}</b><span class="mono">'
            f'{e(report.new_path if c.new_line else report.old_path)}:{c.line}</span></div>'
            f'<div class="what"><p>{word_diff(c.old, c.new) if c.kind == "modified" else e(c.text)}'
            f'</p><p class="why">{e("; ".join(c.reasons))}</p></div></li>' for c in quiet)
        html += ('<h3 style="margin-top:40px">Edits that are not requirements</h3>'
                 '<p class="lead-in">Context prose and moved sentences. They count for little in '
                 'the scores.</p><ol class="changes quiet">' + rows + "</ol>")
    return html


def _why(imp: Impact, report: Report) -> str:
    by_id = {c.cid: c for c in report.changes}
    parts = []
    for lk in imp.links[:3]:
        c = by_id[lk.change]
        name = c.ids[0] if c.ids else c.cid
        parts.append(f'<span class="ev"><b>{e(name)}</b> {e(lk.evidence)}</span>')
    more = len(imp.links) - 3
    if more > 0:
        parts.append(f'<span class="ev">and {plural(more, "more change", "more changes")}</span>')
    return "".join(parts)


def _reach_table(report: Report) -> str:
    rows = []
    for ring in (1, 2, 3):
        group = report.by_ring(ring)
        for n, imp in enumerate(group):
            it = imp.item
            src = f"{it.source}:{it.line}" if it.line else it.source
            title = e(it.title)
            key = e(it.key if it.kind != "test" else src)
            stale = (f'<span class="stale-tag"> still says {e(imp.stale[0])}</span>'
                     if imp.stale else "")
            cls = ' class="ring-start"' if n == 0 and ring > 1 else ""
            ring_cell = (f'<span class="ring-name">{RING_LABEL[ring]}</span>' if n == 0 else "")
            rows.append(
                f'<tr{cls}><td>{ring_cell}</td>'
                f'<td class="num score">{imp.points}<span class="meter" aria-hidden="true">'
                f'<i style="width:{imp.points * 0.64:.0f}px"></i></span></td>'
                f'<td class="item"><b>{title}</b><span class="mono">{key}</span>{stale}</td>'
                f"<td>{KIND_ONE[it.kind]}</td><td class=\"why\">{_why(imp, report)}</td></tr>")
    return ('<div class="scroll"><table><thead><tr><th>Ring</th><th class="num">Impact</th>'
            '<th>Item</th><th>Kind</th><th>Why it is linked</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table></div>")


def _stale(report: Report) -> str:
    by_id = {c.cid: c for c in report.changes}
    rows = []
    for imp in report.impacts:
        if not imp.stale:
            continue
        lk = next((lk for lk in imp.links if lk.method == "value"), imp.links[0])
        c = by_id[lk.change]
        new = next((n for o, n in c.numbers if o == imp.stale[0] and n), "")
        name = c.ids[0] if c.ids else c.cid
        now = f"{name} now says {new}" if new else f"{name} was removed"
        rows.append(f'<li><h3>{e(imp.item.title)}</h3><span class="mono">{e(imp.item.key)}'
                    f'</span><p>Says {e(imp.stale[0])}; {e(now)}. Update the '
                    f'{KIND_ONE[imp.item.kind]} before it ships the old rule.</p></li>')
    return '<ul class="fixes">' + "".join(rows) + "</ul>"


def _orphans(report: Report) -> str:
    rows = []
    for c in report.orphans:
        name = c.ids[0] if c.ids else c.cid
        what = ("Nothing downstream mentions it. Write the story and at least one acceptance "
                "test." if c.kind == "added" else
                "Nothing downstream mentions it. Check that the old behaviour has an owner "
                "and a test, or that it really is gone." if c.kind == "removed" else
                "Nothing downstream mentions it. Find who implemented the old wording.")
        rows.append(f'<li><h3>{e(name)}: {e(c.text)}</h3><p>{e(what)}</p></li>')
    return '<ul class="fixes">' + "".join(rows) + "</ul>"


def _untouched(report: Report) -> str:
    hit = {i.item.key for i in report.impacts}
    parts = []
    for kind in KINDS:
        rest = [i for i in report.items if i.kind == kind and i.key not in hit]
        if rest:
            names = ", ".join(short_key(i) for i in rest[:12])
            more = f" and {len(rest) - 12} more" if len(rest) > 12 else ""
            parts.append(f"<b>{KIND_LABEL[kind]}</b> ({len(rest)}): {e(names)}{e(more)}")
    if not parts:
        return '<p class="calm">Every mapped item is inside the rings.</p>'
    return "".join(f'<p class="calm">{p}</p>' for p in parts)


def _method(report: Report) -> str:
    s = report.settings
    items = [
        ("Diff", "Both versions are split into sentences with their heading path. difflib aligns "
         "them; leftovers are paired as moves (same text), by shared requirement id, then by "
         "word similarity of 0.5 or more. Sentences without an id, an obligation word or a list "
         "marker count as context prose at 30% weight."),
        ("Change size", "Removed 100, added 70, moved 15, reworded 35 plus 65 times how much "
         "the wording moved. A changed number (30 days to 14 days) lifts it to 90, a flipped "
         "negation to 95, a changed obligation (should to must) to 80."),
        ("Links", "Shared requirement id 1.0; trace-graph edge at its confidence; still quotes "
         "a removed value 0.9; TF-IDF cosine of 0.18 or more up to 0.85; tests or endpoints "
         "that cite a reached story 0.8 times that story's link."),
        ("Impact", "Change size times link strength, combined over changes as independent "
         "chances: 1 − Π(1 − impact). Direct 50 and up, likely 25 to 49, possible "
         f"{round(float(s.get('min_impact', 0.1)) * 100)} to 24."),
        ("Blast radius", f"The summed impact of reached items over all {len(report.items)} "
         "mapped items, out of 100. Contained under 10, moderate under 25, wide under 45, "
         "severe from 45."),
    ]
    return '<dl class="method">' + "".join(f"<dt>{e(k)}</dt><dd>{e(v)}</dd>"
                                           for k, v in items) + "</dl>"


@enhance_report
def render_html(report: Report) -> str:
    sections = []
    sections.append(
        '<section aria-labelledby="changed"><h2 id="changed">What changed</h2>'
        f'<p class="lead-in">{plural(len(real_changes(report)), "requirement change", "requirement changes")}'
        f" between <span class=\"mono\">{e(report.old_path)}</span> and "
        f'<span class="mono">{e(report.new_path)}</span>, in the order of the new version.</p>'
        f"{_changes(report)}</section>")
    if report.impacts:
        sections.append(
            '<section aria-labelledby="reach"><h2 id="reach">What it reaches</h2>'
            '<p class="lead-in">Every affected item, strongest first, with the evidence that '
            "ties it to the change.</p>" + _reach_table(report) + "</section>")
    if report.stale_count:
        sections.append(
            '<section aria-labelledby="stale"><h2 id="stale">Still quoting the old rule</h2>'
            '<p class="lead-in">These items repeat a value the new version replaced. They are '
            "the cheapest fixes and the likeliest bugs.</p>" + _stale(report) + "</section>")
    if report.orphans:
        sections.append(
            '<section aria-labelledby="orphans"><h2 id="orphans">Changes nothing covers</h2>'
            '<p class="lead-in">No story, test or endpoint is linked to these changes, so '
            "nobody will notice if they are not built.</p>" + _orphans(report) + "</section>")
    if report.items:
        sections.append('<section aria-labelledby="calm"><h2 id="calm">Outside the rings</h2>'
                        + _untouched(report) + "</section>")
    if report.llm_note:
        sections.append(f'<section aria-labelledby="llm"><h2 id="llm">Commentary</h2>'
                        f'<p class="lead-in">{e(report.llm_note)}</p>'
                        f'<p class="commentary">{e(report.llm_commentary)}</p></section>')
    if report.warnings:
        sections.append('<section aria-labelledby="warn"><h2 id="warn">Warnings</h2>'
                        '<ul class="warn">' + "".join(f"<li>{e(w)}</li>" for w in
                                                       report.warnings[:50]) + "</ul></section>")
    sections.append(
        '<section aria-labelledby="method"><h2 id="method">How the scores work</h2>'
        '<p class="lead-in">Rules and arithmetic, no model: the same two versions and the same '
        "exports give the same map every time.</p>" + _method(report)
        + f'<code class="snippet">{e(badge_markdown(report))}</code></section>')
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="generator" content="{TOOL} {__version__}">
<title>{e(report.title)}: {TOOL}</title>
<style>{_css()}</style>
</head>
<body>
<a class="skip" href="#main">Skip to details</a>
<header class="band">
<div class="wrap lede">
<div class="text">
<p class="meta">{_meta(report)}</p>
<h1>{_title_html(report)}</h1>
<p class="context">{e(report.context)}</p>
</div>
{_figures(report)}
{_map(report)}
</div>
</header>
<main id="main" class="wrap">
{"".join(sections)}
</main>
<footer class="wrap">
<p class="lockup"><b>{TOOL}</b><span>Part of the PM tools family</span><a href="https://{REPO}">{REPO}</a></p>
<p class="small">Generated locally by {TOOL} {__version__}. Nothing was uploaded; this file loads nothing from the network.</p>
</footer>
</body>
</html>
"""
