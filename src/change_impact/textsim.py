"""Deterministic text tools: identifiers, tokens, a light stemmer and TF-IDF cosine.

No model and no randomness: the same text always gives the same tokens and scores.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Iterable

# Requirement / ticket identifiers: BR-4, REQ-12, FR-1.2, RET-108, US_7.
ID_RE = re.compile(r"\b([A-Z][A-Z0-9]{1,9})[-_](\d+(?:\.\d+)*)\b")
WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9]*|\d+(?:\.\d+)?")
CAMEL_RE = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
# A number with an optional unit: "30 days", "$500", "5 business days", "3%".
NUMBER_RE = re.compile(
    r"(?<![\w.])([$€£]?\d+(?:[.,]\d+)?)\s*(%|percent|business days?|working days?|days?|"
    r"hours?|minutes?|mins?|seconds?|weeks?|months?|years?|items?|attempts?|times|"
    r"usd|eur|gbp|ms|mb|gb|kb)?(?!\w)(?!\.\d)", re.I)
MODALS = ("must not", "shall not", "must", "shall", "will", "should", "may", "can", "could")
MODAL_RE = re.compile(r"\b(" + "|".join(m.replace(" ", r"\s+") for m in MODALS) + r")\b", re.I)

STOP = frozenset("""
a about above after again against all also am an and any are as at be because been before being
below between both but by can could did do does doing down during each either else etc few for
from further had has have having he her here hers him his how i if in into is it its itself just
me more most my no nor not now of off on once only or other our ours out over own same she so
some such than that the their them then there these they this those through to too under until
up upon us very via was we were what when where which while who whom why will with within
without would you your yours shall should must may might able new old given then when user
users system feature support supports allow allows ensure ensures per e g ie eg
""".split())


def ids_in(text: str) -> list[str]:
    """Identifiers in order of first appearance, normalised to ``ABC-12``."""
    seen: dict[str, None] = {}
    for m in ID_RE.finditer(text):
        seen.setdefault(f"{m.group(1)}-{m.group(2)}", None)
    return list(seen)


def stem(word: str) -> str:
    """A tiny suffix stripper: refunds/refunded/refunding -> refund. Good enough for overlap."""
    w = word.lower()
    if len(w) <= 3 or w.isdigit():
        return w
    for suf, rep in (("ies", "y"), ("ing", ""), ("ed", ""), ("es", ""), ("s", ""), ("ly", "")):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            w = w[: len(w) - len(suf)] + rep
            break
    if w.endswith("e") and len(w) > 4:
        w = w[:-1]
    return w


def words(text: str) -> list[str]:
    """Split prose, snake_case, kebab-case, camelCase and URL paths into lower-case words."""
    text = CAMEL_RE.sub(" ", text.replace("_", " ").replace("/", " ").replace("-", " "))
    return [w.lower() for w in WORD_RE.findall(text)]


def tokens(text: str) -> list[str]:
    """Content tokens: stemmed words minus stop words and bare numbers."""
    out = []
    for w in words(text):
        if w in STOP or w.isdigit() or len(w) < 3:
            continue
        out.append(stem(w))
    return out


def surface_forms(texts: Iterable[str]) -> dict[str, str]:
    """stem -> the first word that produced it, so evidence reads 'business', not 'busines'."""
    out: dict[str, str] = {}
    for text in texts:
        for w in words(text):
            if w not in STOP and not w.isdigit() and len(w) >= 3:
                out.setdefault(stem(w), w)
    return out


def numbers_in(text: str) -> list[str]:
    """Numbers with their unit, normalised: '30 days', '$500', '5 business days'."""
    out = []
    for m in NUMBER_RE.finditer(text):
        num, unit = m.group(1), (m.group(2) or "").lower()
        if not unit and not num.startswith(("$", "€", "£")):
            continue  # bare numbers are too noisy (ids, list numbers, versions)
        out.append(_fmt_value(num, unit))
    return out


_NO_PLURAL = {"%", "ms", "usd", "eur", "gbp", "mb", "gb", "kb", "times", ""}


def _fmt_value(num: str, unit: str) -> str:
    """'30', 'day' -> '30 days'; '10', 'percent' -> '10%'; '1', 'days' -> '1 day'."""
    if unit in ("%", "percent"):
        return f"{num}%"
    if unit in _NO_PLURAL:
        return f"{num} {unit}".strip()
    words_ = unit.split()
    words_[-1] = re.sub(r"s$", "", words_[-1])
    if num != "1":
        words_[-1] += "s"
    return f"{num} {' '.join(words_)}"


def modal_of(text: str) -> str:
    m = MODAL_RE.search(text)
    return " ".join(m.group(1).lower().split()) if m else ""


def mentions_value(text: str, value: str) -> bool:
    """Does ``text`` quote ``value`` ('30 day') as '30 days', '30-day' or '30 calendar days'?"""
    if value.endswith("%"):
        num = re.escape(value[:-1])
        return re.search(rf"(?<![\w.]){num}\s*(?:%|percent)", text, re.I) is not None
    num, _, unit = value.partition(" ")
    num_re = re.escape(num)
    if not unit:
        return re.search(rf"(?<![\w.]){num_re}(?![\w.])", text) is not None
    unit_re = re.escape(re.sub(r"s$", "", unit.split()[0]))
    pat = rf"(?<![\w.$]){num_re}(?:\s*|-)(?:\w+\s+)?{unit_re}"
    return re.search(pat, text, re.I) is not None


class Tfidf:
    """TF-IDF vectors over a fixed corpus, with cosine similarity."""

    def __init__(self, docs: Iterable[list[str]]) -> None:
        docs = list(docs)
        self.n = max(1, len(docs))
        df: Counter[str] = Counter()
        for d in docs:
            df.update(set(d))
        self.idf = {t: math.log((1 + self.n) / (1 + c)) + 1 for t, c in df.items()}

    def vector(self, toks: list[str]) -> dict[str, float]:
        tf = Counter(toks)
        vec = {t: (1 + math.log(c)) * self.idf.get(t, math.log(1 + self.n) + 1)
               for t, c in tf.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {t: v / norm for t, v in vec.items()}

    @staticmethod
    def cosine(a: dict[str, float], b: dict[str, float]) -> float:
        if len(a) > len(b):
            a, b = b, a
        return sum(v * b.get(t, 0.0) for t, v in a.items())

    @staticmethod
    def shared(a: dict[str, float], b: dict[str, float], n: int = 4) -> list[str]:
        """The terms that contribute most to the cosine, for evidence strings."""
        common = sorted(((a[t] * b[t], t) for t in a if t in b), reverse=True)
        return [t for _, t in common[:n]]
