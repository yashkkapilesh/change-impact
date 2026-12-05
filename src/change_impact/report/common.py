"""Shared design tokens, fonts, text fitting and number formatting for every renderer."""

from __future__ import annotations

import base64
from functools import lru_cache
from importlib import resources

from ..models import KIND_MANY, KIND_ONE, Change, Item, Report

TOOL = "change-impact"
REPO = "github.com/yashkkapilesh/change-impact"

# Signature: a seismic ripple map. Lime field and rings, ink on white paper.
LIME = "#65A30D"
LIME_DEEP = "#3F6212"  # lime for text and marks on white (AA)
FIELD_INK_2 = "#1F3305"  # secondary text on the lime field (AA on #65A30D)
FIELD_RULE = "#4D7D0A"
BAND_1 = "#DDEFC4"  # ring tints, flat, strongest inside
BAND_2 = "#EAF5DA"
BAND_3 = "#F5FAEE"
PAPER = "#FFFFFF"
INK = "#111111"
INK_2 = "#555555"
RULE = "#E4E4E4"
STALE = "#C2261D"  # items that still quote a changed value

SANS = ('"Schibsted Grotesk", ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, '
        'sans-serif')
MONO = '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace'

# Average advance widths in em, used to fit text without a layout engine.
SANS_EM = {400: 0.50, 500: 0.52, 600: 0.54, 700: 0.55, 800: 0.56, 900: 0.58}
MONO_EM = 0.6


# --------------------------------------------------------------------------- words


def plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def kind_count(n: int, kind: str) -> str:
    return f"{n} {KIND_ONE[kind] if n == 1 else KIND_MANY[kind]}"


def real_changes(report: Report) -> list[Change]:
    return [c for c in report.changes if c.kind != "moved" and not c.prose]


def tail(report: Report) -> str:
    """The headline without the hero number: 'items reached by 6 requirement changes'."""
    n = len(real_changes(report))
    if not n:
        return "changes: the two versions match"
    return f"items reached by {plural(n, 'requirement change', 'requirement changes')}"


def short_key(item: Item) -> str:
    """A label for the map: story keys as they are, tests by name, endpoints as METHOD /path."""
    if item.kind == "test":
        return item.title.replace("_", " ")
    return item.key


def figures(report: Report) -> list[tuple[str, str]]:
    """The key figures shown on every surface: (value, sentence-case label)."""
    return [
        (f"{report.blast}", f"blast radius out of 100, {report.rating}"),
        (str(len(report.by_ring(1))), "items hit directly"),
        (str(report.stale_count), "still quote a value that changed"),
        (str(len(report.orphans)), "changes nothing covers yet"),
    ]


def change_label(c: Change) -> str:
    rid = c.ids[0] if c.ids else c.cid
    return rid


# --------------------------------------------------------------------------- text fitting


def truncate(text: str, max_chars: int) -> str:
    """Collapse whitespace and cut to ``max_chars`` with an ellipsis."""
    text = " ".join(str(text).split())
    if max_chars <= 0:
        return ""
    if len(text) <= max_chars:
        return text
    if max_chars == 1:
        return "…"
    return text[: max_chars - 1].rstrip() + "…"


def text_width(text: str, size: float, weight: int = 400, mono: bool = False) -> float:
    em = MONO_EM if mono else SANS_EM.get(weight, 0.55)
    return len(text) * size * em


def chars_for(width: float, size: float, weight: int = 400, mono: bool = False) -> int:
    em = MONO_EM if mono else SANS_EM.get(weight, 0.55)
    return max(1, int(width // (size * em)))


def wrap(text: str, max_chars: int, max_lines: int) -> list[str]:
    """Greedy word wrap into at most ``max_lines`` lines; overflow ends in an ellipsis."""
    lines: list[str] = []
    cur = ""
    for word in str(text).split():
        cand = f"{cur} {word}" if cur else word
        if len(cand) <= max_chars:
            cur = cand
            continue
        if cur:
            lines.append(cur)
        cur = word if len(word) <= max_chars else truncate(word, max_chars)
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = [*lines[: max_lines - 1], truncate(" ".join(lines[max_lines - 1:]), max_chars)]
    return lines or [""]


def fit_headline(text: str, width: float, sizes: tuple[int, ...], max_lines: int,
                 weight: int = 800) -> tuple[int, list[str]]:
    """Largest size at which ``text`` fits in ``max_lines`` lines of ``width`` px; else the
    smallest size with the last line ellipsized."""
    for size in sizes:
        n = chars_for(width, size, weight)
        lines = wrap(text, n, max_lines + 1)
        if len(lines) <= max_lines and not lines[-1].endswith("…"):
            return size, lines
    size = sizes[-1]
    return size, wrap(text, chars_for(width, size, weight), max_lines)


def fit_size(text: str, width: float, start: int, minimum: int, weight: int = 900) -> int:
    """Largest font size from ``start`` down to ``minimum`` at which one line fits."""
    size = start
    while size > minimum and text_width(text, size, weight) > width:
        size -= 2
    return size


# --------------------------------------------------------------------------- fonts


@lru_cache(maxsize=4)
def _font_b64(name: str) -> str:
    data = resources.files("change_impact").joinpath("assets", "fonts", name).read_bytes()
    return base64.b64encode(data).decode("ascii")


def font_face_css(mono: bool = True) -> str:
    """``@font-face`` rules with the bundled OFL fonts embedded as data URIs."""
    css = ("@font-face{font-family:\"Schibsted Grotesk\";font-style:normal;"
           "font-weight:400 900;font-display:swap;src:url(data:font/woff2;base64,"
           f"{_font_b64('schibsted-grotesk.woff2')}) format(\"woff2\")}}")
    if mono:
        css += ("@font-face{font-family:\"JetBrains Mono\";font-style:normal;"
                "font-weight:400 700;font-display:swap;src:url(data:font/woff2;base64,"
                f"{_font_b64('jetbrains-mono.woff2')}) format(\"woff2\")}}")
    return css
