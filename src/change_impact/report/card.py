"""SVG share card (1200x630): the finding on a lime field, the ripple map on a sheet of white
paper. Self-contained: fonts embedded as data URIs, no external images, every string from the
input escaped and fitted with an ellipsis."""

from __future__ import annotations

from html import escape

from ..models import Report
from .common import (
    FIELD_INK_2,
    FIELD_RULE,
    INK,
    LIME,
    PAPER,
    REPO,
    SANS,
    TOOL,
    chars_for,
    fit_headline,
    fit_size,
    font_face_css,
    tail,
    truncate,
)
from .ripple import CARD_CSS, ripple

W, H, M = 1200, 630, 64
SHEET_X = 600
SHEET_BOTTOM = 548
TEXT_W = SHEET_X - M - 48
SHADOW = "#4D7D0A"


def _e(text: object) -> str:
    return escape(str(text), quote=True)


def render_svg(report: Report) -> str:
    hero = report.hero
    top = truncate(f"{report.old_path} → {report.new_path}", chars_for(TEXT_W, 22, 700))
    hero_size = fit_size(hero, TEXT_W, 150, 88, 900)
    size, lines = fit_headline(tail(report), TEXT_W, (52, 48, 44, 40), 2)
    hero_y = 112 + round(hero_size * 0.76)
    head_y = hero_y + size + 22
    headline = "".join(
        f'<text x="{M}" y="{head_y + i * (size + 4)}" font-size="{size}" font-weight="800" '
        f'fill="{INK}" letter-spacing="-1">{_e(line)}</text>' for i, line in enumerate(lines))
    figs = [(str(report.blast), "blast radius"),
            (str(len(report.by_ring(1))), "hit directly"),
            (str(report.stale_count), "stale values")]
    col = TEXT_W // 3
    fig_y = head_y + (len(lines) - 1) * (size + 4) + 100
    figures = "".join(
        f'<text x="{M + i * col}" y="{fig_y}" font-size="44" font-weight="800" fill="{INK}" '
        f'letter-spacing="-0.5">{_e(v)}</text>'
        f'<text x="{M + i * col}" y="{fig_y + 28}" font-size="18" fill="{FIELD_INK_2}">'
        f'{_e(truncate(lab, chars_for(col - 20, 18)))}</text>'
        for i, (v, lab) in enumerate(figs))
    rules = "".join(
        f'<line x1="{M + i * col - 20}" y1="{fig_y - 42}" x2="{M + i * col - 20}" '
        f'y2="{fig_y + 34}" stroke="{FIELD_RULE}" stroke-width="1.5"/>' for i in (1, 2))
    sw = W - SHEET_X
    radius = 206
    cx = SHEET_X + sw / 2
    cy = 270
    label = f"{report.title}. Blast radius {report.blast} out of 100 ({report.rating})."
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{_e(label)}">
<title>{_e(label)}</title>
<style>{font_face_css(mono=False)}{CARD_CSS}</style>
<rect width="{W}" height="{H}" fill="{LIME}"/>
<g font-family='{SANS}'>
<text x="{M}" y="100" font-size="22" font-weight="700" fill="{INK}">{_e(top)}</text>
<text x="{M}" y="{hero_y}" font-size="{hero_size}" font-weight="900" fill="{INK}" letter-spacing="-4">{_e(hero)}</text>
{headline}
{rules}
{figures}
<text x="{M}" y="{H - M + 12}" font-size="20" fill="{INK}"><tspan font-weight="700">{TOOL}</tspan><tspan dx="16" fill="{FIELD_INK_2}">Part of the PM tools family</tspan><tspan dx="16" fill="{FIELD_INK_2}">{REPO}</tspan></text>
<rect x="{SHEET_X + 8}" y="0" width="{sw}" height="{SHEET_BOTTOM + 8}" fill="{SHADOW}"/>
<rect x="{SHEET_X}" y="0" width="{sw}" height="{SHEET_BOTTOM}" fill="{PAPER}"/>
{ripple(report, cx, cy, radius, font=17, side_w=(sw - 2 * radius) / 2 - 2, callouts=0, dot=8)}
</g>
</svg>
"""
