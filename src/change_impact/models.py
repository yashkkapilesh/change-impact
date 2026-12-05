"""Plain data classes shared by the parser, the engine and every renderer."""

from __future__ import annotations

from dataclasses import dataclass, field

KINDS = ("story", "test", "endpoint")
KIND_LABEL = {"story": "Stories", "test": "Tests", "endpoint": "Endpoints"}
KIND_ONE = {"story": "story", "test": "test", "endpoint": "endpoint"}
KIND_MANY = {"story": "stories", "test": "tests", "endpoint": "endpoints"}
RINGS = (1, 2, 3)
RING_LABEL = {1: "direct", 2: "likely", 3: "possible"}


@dataclass
class Sentence:
    """One requirement-bearing sentence of a document version."""

    text: str
    section: str  # heading path, "Returns > Window"
    line: int  # 1-based line in its file
    ids: list[str] = field(default_factory=list)
    listed: bool = False  # a list item or table row


@dataclass
class Change:
    """One sentence-level change between the old and the new document."""

    cid: str  # C1, C2...
    kind: str  # added | removed | modified | moved
    section: str
    old: str = ""
    new: str = ""
    old_line: int = 0
    new_line: int = 0
    ids: list[str] = field(default_factory=list)
    magnitude: float = 0.0  # 0..1, how much the meaning moved
    similarity: float = 0.0  # old vs new text, for modified
    numbers: list[tuple[str, str]] = field(default_factory=list)  # (old value, new value)
    modal: tuple[str, str] | None = None  # e.g. ("should", "must")
    reasons: list[str] = field(default_factory=list)
    reach: int = 0  # how many items this change touches (filled by the engine)
    prose: bool = False  # neither version reads as a requirement (no id, modal or list)

    @property
    def text(self) -> str:
        return self.new or self.old

    @property
    def line(self) -> int:
        return self.new_line or self.old_line


@dataclass
class Item:
    """A downstream artifact: a story, a test or an API endpoint."""

    kind: str  # story | test | endpoint
    key: str  # RET-12, tests/test_refunds.py::test_window, POST /refunds
    title: str
    text: str = ""  # everything searchable (title, description, steps, tags)
    source: str = ""  # file the item came from
    line: int = 0
    refs: list[str] = field(default_factory=list)  # requirement / story ids it mentions
    status: str = ""


@dataclass
class Link:
    """Why a change reaches an item, and how strongly."""

    change: str  # change id
    item: str  # item key
    method: str  # id | trace | value | lexical | via-story
    strength: float  # 0..1 confidence that the item depends on the changed text
    impact: float  # magnitude x strength
    evidence: str = ""


@dataclass
class Impact:
    """An item that the change set reaches, with its combined impact."""

    item: Item
    score: float  # 0..1, 1 - prod(1 - link impacts)
    ring: int  # 1 direct, 2 likely, 3 possible
    links: list[Link] = field(default_factory=list)
    stale: list[str] = field(default_factory=list)  # old values it still quotes

    @property
    def points(self) -> int:
        return round(self.score * 100)


@dataclass
class Report:
    old_path: str
    new_path: str
    changes: list[Change]
    items: list[Item]
    impacts: list[Impact]  # sorted, strongest first
    orphans: list[Change]  # changes that reach nothing mapped
    blast: int  # 0..100
    rating: str  # contained | moderate | wide | severe
    title: str
    hero: str
    context: str
    sources: dict[str, list[str]] = field(default_factory=dict)
    settings: dict[str, object] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    llm_note: str = ""
    llm_commentary: str = ""

    def by_ring(self, ring: int) -> list[Impact]:
        return [i for i in self.impacts if i.ring == ring]

    def by_kind(self, kind: str) -> list[Impact]:
        return [i for i in self.impacts if i.item.kind == kind]

    def total(self, kind: str | None = None) -> int:
        return sum(1 for i in self.items if kind is None or i.kind == kind)

    @property
    def stale_count(self) -> int:
        return sum(1 for i in self.impacts if i.stale)
