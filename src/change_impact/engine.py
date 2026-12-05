"""The impact engine: which stories, tests and endpoints does a requirement change reach?

For every change and every item the engine looks for evidence, strongest first:

==========  ========  ===============================================================
method      strength  rule
==========  ========  ===============================================================
id          1.00      the item cites a requirement id the changed sentence carries
trace       edge      a trace-graph edge joins the requirement id and the item
value       0.90      the item still quotes a value the change removed (30 days)
lexical     <= 0.85   TF-IDF cosine of the changed text and the item >= 0.18;
                      strength = min(0.85, cosine / 0.6)
via-story   0.80 x s  a test or endpoint cites a story the change reaches with s
==========  ========  ===============================================================

A link's impact is ``change magnitude x strength``. An item's impact combines its links as
independent chances: ``1 - prod(1 - impact)``. Rings: direct >= 0.5, likely >= 0.25,
possible >= ``min_impact`` (default 0.1); below that the item is not affected.

Blast radius (0 to 100) is the summed impact of affected items divided by every mapped item,
so it reads as "how much of the mapped surface moves". Ratings: contained < 10, moderate < 25,
wide < 45, severe otherwise.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import KIND_MANY, KIND_ONE, KINDS, Change, Impact, Item, Link, Report
from .textsim import Tfidf, ids_in, mentions_value, surface_forms, tokens

RING_DIRECT = 0.5
RING_LIKELY = 0.25
LEXICAL_CAP = 0.85
LEXICAL_FULL = 0.6  # cosine that earns the full lexical strength
VALUE_STRENGTH = 0.9
VIA_STORY = 0.8
RATINGS = ((10, "contained"), (25, "moderate"), (45, "wide"), (101, "severe"))


@dataclass
class Options:
    min_impact: float = 0.1
    lexical_threshold: float = 0.18
    trace: list[tuple[str, str, float]] = field(default_factory=list)


def ring_of(score: float, min_impact: float = 0.1) -> int:
    if score >= RING_DIRECT:
        return 1
    if score >= RING_LIKELY:
        return 2
    if score >= min_impact:
        return 3
    return 0


def rating_of(blast: int) -> str:
    return next(name for limit, name in RATINGS if blast < limit)


def _change_tokens(c: Change) -> list[str]:
    # Section words count once; both versions of the sentence count.
    return tokens(f"{c.old} {c.new}") + list(dict.fromkeys(tokens(c.section)))


def _trace_index(edges: list[tuple[str, str, float]]) -> dict[str, dict[str, float]]:
    idx: dict[str, dict[str, float]] = {}
    for a, b, conf in edges:
        for x, y in ((a, b), (b, a)):
            cur = idx.setdefault(x.upper(), {})
            cur[y.upper()] = max(conf, cur.get(y.upper(), 0.0))
    return idx


def _item_ids(item: Item) -> set[str]:
    return {*item.refs, *ids_in(item.key)}


def link(changes: list[Change], items: list[Item], opts: Options) -> list[Link]:
    """Every (change, item) link with its strongest evidence."""
    tf = Tfidf([*(_change_tokens(c) for c in changes), *(tokens(i.text) for i in items)])
    cvec = {c.cid: tf.vector(_change_tokens(c)) for c in changes}
    ivec = {i.key: tf.vector(tokens(i.text)) for i in items}
    trace = _trace_index(opts.trace)
    surface = surface_forms([*(f"{c.old} {c.new} {c.section}" for c in changes),
                             *(i.text for i in items)])
    links: list[Link] = []
    for c in changes:
        stale_values = [old for old, _new in c.numbers if old] if c.kind != "added" else []
        for it in items:
            best: tuple[float, str, str] = (0.0, "", "")
            shared = sorted(set(c.ids) & _item_ids(it))
            if shared:
                best = (1.0, "id", f"cites {', '.join(shared)}")
            if best[0] < 1.0 and trace:
                for rid in c.ids:
                    conf = trace.get(rid.upper(), {}).get(it.key.upper(), 0.0)
                    if conf > best[0]:
                        best = (conf, "trace", f"trace-graph edge {rid} to {it.key}")
            if best[0] < VALUE_STRENGTH:
                quoted = [v for v in stale_values if mentions_value(it.text, v)]
                if quoted:
                    best = (VALUE_STRENGTH, "value", f"still says {quoted[0]}")
            if best[0] < LEXICAL_CAP:
                cos = Tfidf.cosine(cvec[c.cid], ivec[it.key])
                if cos >= opts.lexical_threshold:
                    s = min(LEXICAL_CAP, cos / LEXICAL_FULL)
                    if s > best[0]:
                        terms = [surface.get(t, t) for t in
                                 Tfidf.shared(cvec[c.cid], ivec[it.key])]
                        best = (s, "lexical", f"shares {', '.join(terms)} ({cos:.2f})")
            if best[0] > 0:
                links.append(Link(change=c.cid, item=it.key, method=best[1],
                                  strength=round(best[0], 4),
                                  impact=round(c.magnitude * best[0], 4), evidence=best[2]))
    # Second hop: tests and endpoints that cite a story the change reaches.
    story_keys = {i.key.upper(): i.key for i in items if i.kind == "story"}
    by_pair = {(lk.change, lk.item): lk for lk in links}
    mag = {c.cid: c.magnitude for c in changes}
    for it in items:
        if it.kind == "story":
            continue
        cited = [story_keys[r.upper()] for r in it.refs if r.upper() in story_keys]
        for skey in cited:
            for c in changes:
                via = by_pair.get((c.cid, skey))
                if via is None:
                    continue
                s = round(VIA_STORY * via.strength, 4)
                cur = by_pair.get((c.cid, it.key))
                if cur is None or cur.strength < s:
                    new = Link(change=c.cid, item=it.key, method="via-story", strength=s,
                               impact=round(mag[c.cid] * s, 4), evidence=f"tests story {skey}")
                    if cur is not None:
                        links.remove(cur)
                    links.append(new)
                    by_pair[(c.cid, it.key)] = new
    return links


def combine(items: list[Item], links: list[Link], changes: list[Change],
            opts: Options) -> list[Impact]:
    by_item: dict[str, list[Link]] = {}
    for lk in links:
        by_item.setdefault(lk.item, []).append(lk)
    change_of = {c.cid: c for c in changes}
    out: list[Impact] = []
    for it in items:
        lks = by_item.get(it.key, [])
        if not lks:
            continue
        rest = 1.0
        for lk in lks:
            rest *= 1 - lk.impact
        score = round(1 - rest, 4)
        ring = ring_of(score, opts.min_impact)
        if not ring:
            continue
        lks.sort(key=lambda lk: (-lk.impact, int(lk.change[1:])))
        stale = []
        for lk in lks:
            c = change_of[lk.change]
            if c.kind != "added":
                stale += [o for o, _ in c.numbers if o and mentions_value(it.text, o)]
        out.append(Impact(item=it, score=score, ring=ring, links=lks,
                          stale=list(dict.fromkeys(stale))))
    out.sort(key=lambda i: (-i.score, KINDS.index(i.item.kind), i.item.key))
    return out


def _join(parts: list[str]) -> str:
    if len(parts) <= 1:
        return "".join(parts)
    return ", ".join(parts[:-1]) + " and " + parts[-1]


def _count(n: int, kind: str) -> str:
    return f"{n} {KIND_ONE[kind] if n == 1 else KIND_MANY[kind]}"


def headline(changes: list[Change], impacts: list[Impact], total: int) -> tuple[str, str]:
    """(title, hero): the finding as a sentence and the number to set large."""
    real = [c for c in changes if c.kind != "moved" and not c.prose]
    if not real:
        return "No requirement changed between the two versions", "0"
    n = len(real)
    what = "requirement change" if n == 1 else "requirement changes"
    verb = "reaches" if n == 1 else "reach"
    if not impacts:
        return f"{n} {what} {verb} nothing mapped yet", "0"
    k = len(impacts)
    hero = f"{k} of {total}" if total else f"{k}"
    return f"{n} {what} {verb} {hero} items", hero


def context_line(report_impacts: list[Impact], changes: list[Change], orphans: list[Change],
                 items: list[Item]) -> str:
    if not changes:
        return "The two versions say the same thing, sentence for sentence."
    rings = [sum(1 for i in report_impacts if i.ring == r) for r in (1, 2, 3)]
    ring_txt = _join([f"{n} {w}" for n, w in zip(rings, ("direct", "likely", "possible"),
                                                     strict=True) if n])
    kinds = _join([_count(sum(1 for i in report_impacts if i.item.kind == k), k) for k in KINDS
                   if any(i.item.kind == k for i in report_impacts)])
    parts = []
    if report_impacts:
        parts.append(f"{ring_txt} across {kinds}.")
    else:
        mapped = _join([_count(sum(1 for i in items if i.kind == k), k) for k in KINDS
                        if any(i.kind == k for i in items)]) or "no items"
        parts.append(f"None of the {mapped} mapped depend on the changed text.")
    stale = sum(1 for i in report_impacts if i.stale)
    if stale:
        parts.append(f"{stale} still {'quotes' if stale == 1 else 'quote'} a value the new "
                     "version changed.")
    if orphans:
        o = len(orphans)
        parts.append(f"{o} {'change reaches' if o == 1 else 'changes reach'} nothing mapped, "
                     f"so nothing tests {'it' if o == 1 else 'them'} yet.")
    return " ".join(parts)


def analyze(old_path: str, new_path: str, changes: list[Change], items: list[Item],
            opts: Options | None = None, sources: dict[str, list[str]] | None = None,
            warnings: list[str] | None = None) -> Report:
    opts = opts or Options()
    links = link(changes, items, opts)
    impacts = combine(items, links, changes, opts)
    affected = {i.item.key for i in impacts}
    for c in changes:
        c.reach = len({lk.item for lk in links if lk.change == c.cid and lk.item in affected
                       and lk.impact >= opts.min_impact / 2})
    orphans = [c for c in changes if c.kind != "moved" and not c.prose and c.reach == 0]
    total = len(items)
    blast = round(100 * sum(i.score for i in impacts) / total) if total else 0
    title, hero = headline(changes, impacts, total)
    return Report(
        old_path=old_path, new_path=new_path, changes=changes, items=items, impacts=impacts,
        orphans=orphans, blast=blast, rating=rating_of(blast), title=title, hero=hero,
        context=context_line(impacts, changes, orphans, items), sources=sources or {},
        settings={"min_impact": opts.min_impact, "lexical_threshold": opts.lexical_threshold,
                  "trace_edges": len(opts.trace)},
        warnings=warnings or [])
