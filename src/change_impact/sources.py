"""Load the downstream artifacts a requirement change can reach.

- **Stories**: a Jira or Linear CSV export (headers matched loosely, see ``STORY_ALIASES``).
- **Tests**: a folder scan. Gherkin ``.feature`` files give one item per Scenario (with tags
  and steps); Python, JavaScript/TypeScript, Java, Kotlin, Go, Ruby and C# files give one item
  per test function / ``it()`` / ``test()`` block. Names are split into words.
- **Endpoints**: an OpenAPI 3 / Swagger 2 document (JSON, or the YAML subset OpenAPI uses:
  block mappings and lists, no anchors), or a route scan of a source folder (Express, Flask,
  FastAPI, Spring, Rails, Laravel, ASP.NET attributes, Go ``HandleFunc``).
- **trace-graph DB** (optional): a SQLite file from trace-graph; its edges add links between
  requirement ids and stories/tests.

Every file is untrusted: sizes and counts are capped, nothing is executed, and unreadable
files become warnings.
"""

from __future__ import annotations

import csv
import io
import json
import re
import sqlite3
from pathlib import Path

from .models import Item
from .textsim import ids_in

MAX_FILE = 5 * 1024 * 1024
MAX_ROWS = 20_000
MAX_FILES = 5_000
MAX_CELL = 4_000

STORY_ALIASES = {
    "key": ("issue_key", "key", "id", "identifier", "issue_id", "ticket", "story_id", "number"),
    "title": ("summary", "title", "name", "story", "issue"),
    "text": ("description", "body", "details", "acceptance_criteria", "acceptance",
             "custom_field_acceptance_criteria", "notes"),
    "labels": ("labels", "label", "tags", "components", "component", "epic", "epic_link",
               "parent", "project"),
    "status": ("status", "state", "workflow_state"),
    "links": ("links", "linked_issues", "outward_issue_link_relates", "relates_to",
              "requirements", "requirement", "req", "requirement_ids", "traces_to"),
}

TEST_EXT = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".java", ".kt", ".go", ".rb",
            ".cs", ".feature", ".spec", ".robot"}
SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".tox",
             "target", "vendor", ".next"}

GHERKIN_SCEN_RE = re.compile(r"^\s*(Scenario(?: Outline| Template)?|Example):\s*(.+)$")
GHERKIN_FEAT_RE = re.compile(r"^\s*Feature:\s*(.+)$")
GHERKIN_STEP_RE = re.compile(r"^\s*(Given|When|Then|And|But|\*)\s+(.+)$")
TEST_PATTERNS = [
    re.compile(r"^\s*(?:async\s+)?def\s+(test_\w+)\s*\("),  # python
    re.compile(r"""^\s*(?:it|test|scenario|specify)(?:\.\w+)?\s*\(\s*(['"`])(.+?)\1"""),  # js
    re.compile(r"^\s*func\s+(Test\w+)\s*\("),  # go
    re.compile(r"""^\s*(?:it|test|specify)\s+(['"])(.+?)\1\s+do"""),  # rspec / minitest
]
ANNOTATED_TEST_RE = re.compile(r"@(?:Test|ParameterizedTest|Fact|Theory|TestMethod)\b")
JAVA_METHOD_RE = re.compile(r"^\s*(?:public\s+|private\s+|protected\s+)?(?:async\s+)?"
                            r"(?:void|fun|Task|def)\s+`?([\w ]+?)`?\s*\(")
JS_DESCRIBE_RE = re.compile(r"""^\s*describe(?:\.\w+)?\s*\(\s*(['"`])(.+?)\1""")

HTTP_METHODS = ("get", "post", "put", "patch", "delete", "head", "options")
ROUTE_PATTERNS = [
    # express / koa / fastify / hono:  app.get('/x'  router.post("/x"
    re.compile(r"""\b(?:app|router|api|server|r|route)\.(get|post|put|patch|delete)\s*\(\s*"""
               r"""['"`]([^'"`]+)['"`]"""),
    # fastapi / flask 2:  @app.get("/x")  @router.post("/x")
    re.compile(r"""@\w+\.(get|post|put|patch|delete)\(\s*['"]([^'"]+)['"]"""),
    # spring:  @GetMapping("/x")  @PostMapping(value = "/x")
    re.compile(r"""@(Get|Post|Put|Patch|Delete)Mapping\(\s*(?:value\s*=\s*|path\s*=\s*)?"""
               r"""['"]([^'"]+)['"]"""),
    # asp.net:  [HttpGet("x")]
    re.compile(r"""\[Http(Get|Post|Put|Patch|Delete)\(\s*"([^"]+)"\s*\)\]"""),
    # rails / laravel:  get '/x'  Route::post('/x'
    re.compile(r"""^\s*(?:Route::)?(get|post|put|patch|delete)\s*\(?\s*['"](/[^'"]*)['"]"""),
]
FLASK_RE = re.compile(r"""@\w+\.route\(\s*['"]([^'"]+)['"](?:.*?methods\s*=\s*\[([^\]]*)\])?""")
GO_RE = re.compile(r"""HandleFunc\(\s*"(?:(GET|POST|PUT|PATCH|DELETE)\s+)?([^"]+)\"""")


class SourceError(ValueError):
    pass


def _read(path: Path) -> str:
    size = path.stat().st_size
    if size > MAX_FILE:
        raise SourceError(f"{path}: larger than {MAX_FILE // (1024 * 1024)} MiB")
    return path.read_bytes().decode("utf-8", errors="replace")


def _norm_header(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", h.strip().lower().lstrip("﻿")).strip("_")


def _cell(v: str | None) -> str:
    return " ".join((v or "").split())[:MAX_CELL]


# --------------------------------------------------------------------------- stories


def load_stories(path: str | Path, warnings: list[str]) -> list[Item]:
    p = Path(path)
    text = _read(p)
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    try:
        header = next(reader)
    except StopIteration:
        raise SourceError(f"{p}: empty CSV") from None
    names = [_norm_header(h) for h in header]
    cols: dict[str, list[int]] = {}
    for field, aliases in STORY_ALIASES.items():
        idx = [names.index(a) for a in aliases if a in names]
        # Jira repeats "Labels" columns; take every column with that header.
        for a in aliases:
            idx += [i for i, n in enumerate(names) if n == a and i not in idx]
        cols[field] = idx
    if not cols["key"] and not cols["title"]:
        raise SourceError(f"{p}: needs an issue key/id or a summary/title column "
                          f"(found: {', '.join(header[:12])})")
    items: list[Item] = []
    seen: set[str] = set()
    for n, row in enumerate(reader, start=2):
        if n > MAX_ROWS:
            warnings.append(f"{p.name}: stopped after {MAX_ROWS} rows")
            break
        if not any(c.strip() for c in row):
            continue

        def get(field: str, row: list[str] = row) -> list[str]:
            return [_cell(row[i]) for i in cols[field] if i < len(row) and row[i].strip()]

        key = (get("key") or [""])[0][:80]
        title = (get("title") or [""])[0][:300]
        if not key:
            key = f"row-{n}"
        if key in seen:
            warnings.append(f"{p.name}:{n}: duplicate story {key} skipped")
            continue
        seen.add(key)
        body = " ".join(get("text"))
        labels = " ".join(get("labels"))
        links = " ".join(get("links"))
        own = set(ids_in(key))
        refs = [r for r in ids_in(f"{title} {body} {labels} {links}") if r not in own]
        items.append(Item(kind="story", key=key, title=title or key,
                          text=f"{title} {body} {labels}", source=p.name, line=n, refs=refs,
                          status=(get("status") or [""])[0][:40]))
    return items


# --------------------------------------------------------------------------- tests


def _iter_files(root: Path, exts: set[str], warnings: list[str]) -> list[Path]:
    if root.is_file():
        return [root]
    if not root.is_dir():
        raise SourceError(f"{root}: no such file or folder")
    out: list[Path] = []
    for path in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in path.relative_to(root).parts):
            continue
        if path.is_file() and not path.is_symlink() and path.suffix.lower() in exts:
            out.append(path)
            if len(out) >= MAX_FILES:
                warnings.append(f"{root}: stopped after {MAX_FILES} files")
                break
    return out


def _rel(path: Path, root: Path) -> str:
    try:
        rel = path.relative_to(root if root.is_dir() else root.parent)
    except ValueError:
        rel = Path(path.name)
    return rel.as_posix()


def _gherkin(path: Path, rel: str) -> list[Item]:
    items: list[Item] = []
    feature = ""
    feat_tags = ""
    tags: list[str] = []
    cur: Item | None = None
    for n, line in enumerate(_read(path).split("\n"), 1):
        s = line.strip()
        if s.startswith("@"):
            tags += s.split()
            continue
        m = GHERKIN_FEAT_RE.match(line)
        if m:
            feature = m.group(1).strip()
            feat_tags = " ".join(tags)
            tags = []
            continue
        m = GHERKIN_SCEN_RE.match(line)
        if m:
            name = m.group(2).strip()[:200]
            tag_text = " ".join(tags) + " " + feat_tags
            cur = Item(kind="test", key=f"{rel}:{n}", title=name,
                       text=f"{feature} {name} {tag_text.replace('@', ' ')}", source=rel,
                       line=n, refs=ids_in(tag_text + " " + name))
            items.append(cur)
            tags = []
            continue
        m = GHERKIN_STEP_RE.match(line)
        if m and cur is not None and len(cur.text) < MAX_CELL:
            cur.text += " " + m.group(2)
            cur.refs = list(dict.fromkeys([*cur.refs, *ids_in(m.group(2))]))
    return items


def _code_tests(path: Path, rel: str) -> list[Item]:
    items: list[Item] = []
    suite = ""
    annotated = False
    lines = _read(path).split("\n")
    for n, line in enumerate(lines, 1):
        m = JS_DESCRIBE_RE.match(line)
        if m:
            suite = m.group(2)[:120]
            continue
        if ANNOTATED_TEST_RE.search(line):
            annotated = True
            continue
        name = ""
        if annotated:
            m = JAVA_METHOD_RE.match(line)
            if m:
                name, annotated = m.group(1), False
        if not name:
            for pat in TEST_PATTERNS:
                m = pat.match(line)
                if m:
                    name = m.group(m.lastindex or 1)
                    break
        if not name:
            continue
        # A comment or docstring right above/below often names the requirement.
        near = " ".join(lines[max(0, n - 3): n + 2])
        title = name[:200]
        items.append(Item(kind="test", key=f"{rel}::{title}", title=title,
                          text=f"{suite} {title} {near}", source=rel, line=n,
                          refs=ids_in(f"{title} {near}")))
    return items


def scan_tests(path: str | Path, warnings: list[str]) -> list[Item]:
    root = Path(path)
    items: list[Item] = []
    for f in _iter_files(root, TEST_EXT, warnings):
        rel = _rel(f, root)
        try:
            if f.suffix.lower() == ".feature":
                items += _gherkin(f, rel)
            elif _looks_like_test(f):
                items += _code_tests(f, rel)
        except (OSError, SourceError) as exc:
            warnings.append(f"{rel}: skipped ({exc})")
    return _dedupe(items)


def _looks_like_test(f: Path) -> bool:
    name = f.name.lower()
    parts = {p.lower() for p in f.parts}
    return (name.startswith("test") or "_test." in name or ".test." in name or ".spec." in name
            or "test" in name.rsplit(".", 1)[0][-5:] or bool(parts & {"tests", "test", "spec",
                                                                     "__tests__", "e2e"}))


def _dedupe(items: list[Item]) -> list[Item]:
    seen: dict[str, int] = {}
    for it in items:
        if it.key in seen:
            seen[it.key] += 1
            it.key = f"{it.key}#{seen[it.key]}"
        else:
            seen[it.key] = 1
    return items


# --------------------------------------------------------------------------- endpoints


def _scalar(v: str) -> object:
    v = v.strip()
    if not v:
        return ""
    if v[0] in "\"'" and v[-1:] == v[0] and len(v) >= 2:
        return v[1:-1]
    if v.startswith(("[", "{")):
        try:
            return json.loads(v)
        except ValueError:
            return v
    return v


def parse_yaml(text: str) -> object:
    """Parse the block-style YAML subset OpenAPI files use (mappings, lists, scalars,
    ``|``/``>`` blocks). No anchors, tags or flow-style nesting beyond JSON-compatible."""
    raws = text.split("\n")
    lines: list[tuple[int, str, int]] = []
    for n, raw in enumerate(raws, 1):
        if not raw.strip() or raw.lstrip().startswith("#") or raw.strip() in ("---", "..."):
            lines.append((-1, raw, n))
            continue
        stripped = re.sub(r"\s+#.*$", "", raw) if "'" not in raw and '"' not in raw else raw
        lines.append((len(raw) - len(raw.lstrip(" ")), stripped.strip(), n))
    pos = 0

    def skip() -> None:
        nonlocal pos
        while pos < len(lines) and lines[pos][0] < 0:
            pos += 1

    def block_scalar(indent: int, folded: bool) -> str:
        nonlocal pos
        parts = []
        while pos < len(lines):
            raw = raws[lines[pos][2] - 1]
            if raw.strip() and len(raw) - len(raw.lstrip(" ")) <= indent:
                break
            parts.append(raw.strip())
            pos += 1
        return (" " if folded else "\n").join(parts).strip()

    def parse_node(indent: int) -> object:
        nonlocal pos
        skip()
        if pos >= len(lines):
            return None
        ind, s, _ = lines[pos]
        if ind < indent:
            return None
        if s.startswith("- ") or s == "-":
            out_list: list[object] = []
            while True:
                skip()
                if pos >= len(lines):
                    break
                ind, s, _ = lines[pos]
                if ind != indent or not (s.startswith("- ") or s == "-"):
                    break
                rest = s[1:].strip()
                if not rest:
                    pos += 1
                    out_list.append(parse_node(indent + 1))
                elif re.match(r"^[^\s\"'][^:]*:(\s|$)", rest):
                    # "- key: value" starts a mapping at indent + 2
                    lines[pos] = (indent + 2, rest, lines[pos][2])
                    out_list.append(parse_node(indent + 2))
                else:
                    pos += 1
                    out_list.append(_scalar(rest))
            return out_list
        out: dict[str, object] = {}
        while True:
            skip()
            if pos >= len(lines):
                break
            ind, s, _ = lines[pos]
            if ind != indent:
                break
            m = re.match(r"""^("[^"]*"|'[^']*'|[^:]+?)\s*:(?:\s+(.*))?$""", s)
            if not m:
                pos += 1
                continue
            key = str(_scalar(m.group(1)))
            val = (m.group(2) or "").strip()
            pos += 1
            if val in ("|", ">", "|-", ">-", "|+", ">+"):
                out[key] = block_scalar(indent, val.startswith(">"))
            elif val:
                out[key] = _scalar(val)
            else:
                skip()
                if pos < len(lines) and (lines[pos][0] > indent or (
                        lines[pos][0] == indent and lines[pos][1].startswith("- "))):
                    out[key] = parse_node(lines[pos][0])
                else:
                    out[key] = None
        return out

    return parse_node(0)


def load_openapi(path: Path, warnings: list[str]) -> list[Item]:
    text = _read(path)
    try:
        doc = json.loads(text) if text.lstrip().startswith("{") else parse_yaml(text)
    except (ValueError, RecursionError) as exc:
        raise SourceError(f"{path}: could not parse OpenAPI ({exc})") from None
    if not isinstance(doc, dict) or not isinstance(doc.get("paths"), dict):
        raise SourceError(f"{path}: no 'paths' object; is this an OpenAPI file?")
    items: list[Item] = []
    for route, ops in doc["paths"].items():
        if not isinstance(ops, dict):
            continue
        for method, op in ops.items():
            if str(method).lower() not in HTTP_METHODS:
                continue
            op = op if isinstance(op, dict) else {}
            summary = str(op.get("summary") or "")[:300]
            desc = str(op.get("description") or "")[:MAX_CELL]
            opid = str(op.get("operationId") or "")
            tags = " ".join(str(t) for t in op.get("tags") or [] if isinstance(t, str))
            params = " ".join(str(p.get("name", "")) for p in op.get("parameters") or []
                              if isinstance(p, dict))
            schema_words = _schema_words(op)
            key = f"{str(method).upper()} {route}"
            ext = " ".join(str(v) for k, v in op.items() if str(k).startswith("x-"))
            items.append(Item(kind="endpoint", key=key[:200], title=summary or opid or key,
                              text=f"{route} {summary} {desc} {opid} {tags} {params} "
                                   f"{schema_words} {ext}",
                              source=path.name, refs=ids_in(f"{summary} {desc} {ext} {tags}")))
            if len(items) >= MAX_ROWS:
                warnings.append(f"{path.name}: stopped after {MAX_ROWS} operations")
                return items
    return items


def _schema_words(op: dict[str, object]) -> str:
    """Property names under requestBody/responses, flattened (bounded walk)."""
    found: list[str] = []

    def walk(node: object, depth: int) -> None:
        if depth > 8 or len(found) > 80:
            return
        if isinstance(node, dict):
            props = node.get("properties")
            if isinstance(props, dict):
                found.extend(str(k) for k in props)
            for v in node.values():
                walk(v, depth + 1)
        elif isinstance(node, list):
            for v in node[:50]:
                walk(v, depth + 1)

    walk({k: op.get(k) for k in ("requestBody", "responses", "parameters")}, 0)
    return " ".join(found)


def scan_routes(root: Path, warnings: list[str]) -> list[Item]:
    exts = {".js", ".mjs", ".cjs", ".ts", ".py", ".java", ".kt", ".cs", ".rb", ".php", ".go"}
    items: list[Item] = []
    for f in _iter_files(root, exts, warnings):
        rel = _rel(f, root)
        try:
            lines = _read(f).split("\n")
        except (OSError, SourceError) as exc:
            warnings.append(f"{rel}: skipped ({exc})")
            continue
        for n, line in enumerate(lines, 1):
            found: list[tuple[str, str]] = []
            for pat in ROUTE_PATTERNS:
                m = pat.search(line)
                if m:
                    found.append((m.group(1).upper(), m.group(2)))
                    break
            if not found:
                m = FLASK_RE.search(line)
                if m:
                    meths = re.findall(r"[A-Za-z]+", m.group(2) or "GET")
                    found = [(x.upper(), m.group(1)) for x in meths]
            if not found:
                m = GO_RE.search(line)
                if m:
                    found = [((m.group(1) or "ANY").upper(), m.group(2))]
            near = " ".join(lines[max(0, n - 3): n + 3])
            for method, route in found:
                if not route.startswith("/"):
                    route = "/" + route
                items.append(Item(kind="endpoint", key=f"{method} {route}"[:200],
                                  title=f"{method} {route}", text=f"{route} {near}",
                                  source=rel, line=n, refs=ids_in(near)))
    return _dedupe(items)


def load_endpoints(path: str | Path, warnings: list[str]) -> list[Item]:
    p = Path(path)
    if p.is_dir():
        return scan_routes(p, warnings)
    if not p.is_file():
        raise SourceError(f"{p}: no such file or folder")
    if p.suffix.lower() in (".json", ".yaml", ".yml"):
        return load_openapi(p, warnings)
    return scan_routes(p, warnings)


# --------------------------------------------------------------------------- trace-graph


def load_trace(path: str | Path, warnings: list[str]) -> list[tuple[str, str, float]]:
    """Edges (a, b, confidence) from a trace-graph SQLite DB, opened read-only."""
    p = Path(path)
    if not p.is_file():
        raise SourceError(f"{p}: no such file")
    try:
        con = sqlite3.connect(f"{p.resolve().as_uri()}?mode=ro", uri=True)
    except sqlite3.Error as exc:
        raise SourceError(f"{p}: cannot open ({exc})") from None
    try:
        rows = con.execute("SELECT src, dst, confidence FROM edges LIMIT 200000").fetchall()
    except sqlite3.Error as exc:
        raise SourceError(f"{p}: not a trace-graph database ({exc})") from None
    finally:
        con.close()
    out = []
    for a, b, c in rows:
        try:
            out.append((str(a), str(b), max(0.0, min(1.0, float(c)))))
        except (TypeError, ValueError):
            continue
    if not out:
        warnings.append(f"{p.name}: trace-graph database has no edges")
    return out
