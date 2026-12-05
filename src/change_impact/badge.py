"""shields.io static badge: 'change impact | 25 of 38 items · blast 40'."""

from __future__ import annotations

from urllib.parse import quote

from .models import Report

COLOURS = {"contained": "brightgreen", "moderate": "yellowgreen", "wide": "orange",
           "severe": "red"}


def color_for(report: Report) -> str:
    if not report.items:
        return "lightgrey"
    return COLOURS.get(report.rating, "lightgrey")


def message(report: Report) -> str:
    if not report.items:
        return "nothing mapped"
    return f"{len(report.impacts)} of {len(report.items)} items · blast {report.blast}"


def _esc(part: str) -> str:
    return quote(part.replace("-", "--").replace("_", "__"), safe="")


def badge_url(report: Report) -> str:
    return (f"https://img.shields.io/badge/{_esc('change impact')}-{_esc(message(report))}-"
            f"{color_for(report)}")


def badge_markdown(report: Report, link: str = "") -> str:
    img = f"![change impact: {message(report)}]({badge_url(report)})"
    return f"[{img}]({link})" if link else img
