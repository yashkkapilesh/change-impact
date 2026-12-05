"""Section-aware, sentence-level diff of two versions of a BRD or PRD (Markdown or text).

1. Each version is split into requirement-bearing sentences, each tagged with its heading path
   and line number. Bullets, numbered items, table rows and wrapped paragraphs are handled;
   code blocks and front matter are skipped.
2. ``difflib.SequenceMatcher`` aligns the two sentence lists. Unchanged runs are dropped.
3. What is left is paired deterministically: identical text in another section is a *move*;
   sentences that share a requirement id are a *modification*; then the most similar pairs
   (word-level ratio >= 0.5) are modifications. Everything else is *added* or *removed*.
4. Each change gets a magnitude from 0 to 1: removed 1.0, added 0.7, moved 0.15, modified
   0.35 + 0.65 x (1 - similarity), raised to 0.9 when a number changes (30 days -> 14 days),
   0.95 when a negation flips, and 0.8 when the obligation changes (should -> must).
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from pathlib import Path

from .models import Change, Sentence
from .textsim import ids_in, modal_of, numbers_in

MAX_BYTES = 2 * 1024 * 1024
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
SETEXT_RE = re.compile(r"^(=+|-+)\s*$")
BULLET_RE = re.compile(r"^\s*(?:[-*+]|\d+[.)]|[a-z][.)])\s+(?:\[[ xX]\]\s+)?")
SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])")
MD_INLINE_RE = re.compile(r"(\*\*|__|`|~~)")
LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]*\)")
OBLIGATION = {"must": 3, "shall": 3, "must not": 3, "shall not": 3, "will": 2, "should": 2,
              "may": 1, "can": 1, "could": 1, "": 0}
PROSE_FACTOR = 0.3
NEGATION_RE = re.compile(r"\b(not|never|no longer|cannot|can't|won't)\b", re.I)


class DocError(ValueError):
    pass


def read_doc(path: str | Path) -> str:
    p = Path(path)
    if not p.is_file():
        raise DocError(f"{p}: no such file")
    data = p.read_bytes()
    if len(data) > MAX_BYTES:
        raise DocError(f"{p}: larger than {MAX_BYTES // (1024 * 1024)} MiB")
    return data.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")


def clean_inline(text: str) -> str:
    text = LINK_RE.sub(r"\1", text)
    text = MD_INLINE_RE.sub("", text)
    return " ".join(text.split())


def norm(text: str) -> str:
    return re.sub(r"[\s.;:,!]+$", "", " ".join(text.lower().split()))


def parse(text: str) -> list[Sentence]:
    """Split a document into sentences with their heading path and line number."""
    out: list[Sentence] = []
    stack: list[tuple[int, str]] = []
    para: list[str] = []
    para_line = 0
    para_listed = False
    in_code = False
    lines = text.split("\n")
    start = 0
    if lines and lines[0].strip() == "---":  # front matter
        for i in range(1, min(len(lines), 200)):
            if lines[i].strip() in ("---", "..."):
                start = i + 1
                break

    def section() -> str:
        return " > ".join(t for _, t in stack)

    def flush() -> None:
        nonlocal para
        if para:
            emit(" ".join(para), para_line, para_listed)
            para = []

    def emit(chunk: str, line: int, listed: bool = False) -> None:
        chunk = clean_inline(chunk)
        for s in SENT_SPLIT_RE.split(chunk):
            s = s.strip()
            if len(s) >= 3 and re.search(r"[A-Za-z]", s):
                out.append(Sentence(text=s[:600], section=section(), line=line, ids=ids_in(s),
                                    listed=listed))

    def heading(level: int, title: str) -> None:
        while stack and stack[-1][0] >= level:
            stack.pop()
        stack.append((level, clean_inline(title)[:120]))

    for i in range(start, len(lines)):
        raw = lines[i]
        line = raw.rstrip()
        lineno = i + 1
        if line.lstrip().startswith(("```", "~~~")):
            flush()
            in_code = not in_code
            continue
        if in_code:
            continue
        if not line.strip():
            flush()
            continue
        m = HEADING_RE.match(line)
        if m:
            flush()
            heading(len(m.group(1)), m.group(2))
            continue
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if SETEXT_RE.match(nxt.strip() or "x") and para == [] and not BULLET_RE.match(line) \
                and not line.lstrip().startswith("|"):
            heading(1 if nxt.strip().startswith("=") else 2, line.strip())
            continue
        if SETEXT_RE.match(line.strip()) and out and out[-1].line == lineno - 1:
            continue
        if line.lstrip().startswith("|"):
            flush()
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
                continue
            row = " | ".join(c for c in cells if c)
            if row:
                emit(row, lineno, True)
            continue
        if line.lstrip().startswith(">"):
            line = line.lstrip()[1:]
        if BULLET_RE.match(line):
            flush()
            para = [BULLET_RE.sub("", line, count=1).strip()]
            para_line = lineno
            para_listed = True
            continue
        if not para:
            para_line = lineno
            para_listed = False
        para.append(line.strip())
    flush()
    return out


def _ratio(a: str, b: str) -> float:
    return SequenceMatcher(None, a.lower().split(), b.lower().split(), autojunk=False).ratio()


def _numbers(old: str, new: str) -> list[tuple[str, str]]:
    o, n = numbers_in(old), numbers_in(new)
    gone = [v for v in o if v not in n]
    came = [v for v in n if v not in o]
    pairs: list[tuple[str, str]] = []
    for v in gone:
        unit = v.partition(" ")[2]
        match = next((c for c in came if c.partition(" ")[2] == unit), None)
        if match is None and came and not unit:
            match = came[0]
        if match is not None:
            came.remove(match)
        pairs.append((v, match or ""))
    pairs += [("", v) for v in came]
    return pairs


def score(change: Change) -> Change:
    """Fill magnitude and reasons for one change (see the module docstring)."""
    _score(change)
    if change.prose:
        change.magnitude = round(change.magnitude * PROSE_FACTOR, 4)
        change.reasons = ["context prose, not a requirement"]
    return change


def _score(change: Change) -> None:
    if change.kind == "removed":
        change.magnitude, change.reasons = 1.0, ["requirement removed"]
        change.numbers = [(v, "") for v in numbers_in(change.old)]
        return
    if change.kind == "added":
        change.magnitude, change.reasons = 0.7, ["new requirement"]
        change.numbers = [("", v) for v in numbers_in(change.new)]
        return
    if change.kind == "moved":
        change.magnitude, change.reasons = 0.15, ["moved to another section"]
        return
    sim = _ratio(change.old, change.new)
    change.similarity = sim
    mag = 0.35 + 0.65 * (1 - sim)
    reasons = ["wording changed"]
    change.numbers = [p for p in _numbers(change.old, change.new) if p[0] and p[1]]
    if change.numbers:
        mag = max(mag, 0.9)
        reasons = [f"{a} → {b}" for a, b in change.numbers]
    m_old, m_new = modal_of(change.old), modal_of(change.new)
    if OBLIGATION.get(m_old, 0) != OBLIGATION.get(m_new, 0) and m_old and m_new:
        change.modal = (m_old, m_new)
        mag = max(mag, 0.8)
        reasons.append(f"{m_old} → {m_new}")
    if bool(NEGATION_RE.search(change.old)) != bool(NEGATION_RE.search(change.new)):
        mag = max(mag, 0.95)
        reasons.append("negation flipped")
    change.magnitude = round(min(1.0, mag), 4)
    change.reasons = reasons


def is_requirement(s: Sentence) -> bool:
    """Requirement-bearing: carries an id, an obligation word, or is a list item."""
    labelled = bool(s.ids) and s.text.lstrip("*_[( ").startswith(tuple(s.ids))
    return labelled or bool(modal_of(s.text)) or s.listed


def diff(old: list[Sentence], new: list[Sentence], min_similarity: float = 0.5) -> list[Change]:
    """Sentence-level changes between two parsed versions, in new-document order."""
    a = [norm(s.text) for s in old]
    b = [norm(s.text) for s in new]
    removed: list[int] = []
    added: list[int] = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag in ("replace", "delete"):
            removed.extend(range(i1, i2))
        if tag in ("replace", "insert"):
            added.extend(range(j1, j2))

    pairs: list[tuple[str, int, int]] = []  # (kind, old index, new index)
    # 1. identical text that changed section: a move.
    for i in list(removed):
        j = next((j for j in added if b[j] == a[i]), None)
        if j is not None:
            pairs.append(("moved", i, j))
            removed.remove(i)
            added.remove(j)
    # 2. shared requirement id.
    for i in list(removed):
        if not old[i].ids:
            continue
        j = next((j for j in added if set(old[i].ids) & set(new[j].ids)), None)
        if j is not None:
            pairs.append(("modified", i, j))
            removed.remove(i)
            added.remove(j)
    # 3. most similar pairs first.
    cands = sorted(((_ratio(old[i].text, new[j].text), i, j) for i in removed for j in added
                    if not (old[i].ids and new[j].ids)), key=lambda t: (-t[0], t[1], t[2]))
    for r, i, j in cands:
        if r < min_similarity:
            break
        if i in removed and j in added:
            pairs.append(("modified", i, j))
            removed.remove(i)
            added.remove(j)

    changes: list[Change] = []
    for kind, i, j in pairs:
        changes.append(Change(cid="", kind=kind, section=new[j].section, old=old[i].text,
                              new=new[j].text, old_line=old[i].line, new_line=new[j].line,
                              ids=_merge(old[i].ids, new[j].ids),
                              prose=not (is_requirement(old[i]) or is_requirement(new[j]))))
    changes += [Change(cid="", kind="removed", section=old[i].section, old=old[i].text,
                       old_line=old[i].line, ids=list(old[i].ids),
                       prose=not is_requirement(old[i])) for i in removed]
    changes += [Change(cid="", kind="added", section=new[j].section, new=new[j].text,
                       new_line=new[j].line, ids=list(new[j].ids),
                       prose=not is_requirement(new[j])) for j in added]
    # Order: by position in the new document; removals by where they were.
    changes.sort(key=lambda c: (c.new_line or c.old_line, c.kind != "removed"))
    for n, c in enumerate(changes, 1):
        c.cid = f"C{n}"
        score(c)
    return changes


def _merge(x: list[str], y: list[str]) -> list[str]:
    return list(dict.fromkeys([*x, *y]))
