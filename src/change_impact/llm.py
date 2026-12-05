"""Optional bring-your-own-key commentary (``--llm``). Never runs by default.

What is sent: the changed sentences (old and new text with their requirement ids), the
deterministic scores, and the keys and titles of the affected items with the evidence for each
link. Item descriptions, test bodies, unaffected items and file contents are never sent. The
model writes commentary; it cannot change any number.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

from .models import Report

DEFAULT_ANTHROPIC_MODEL = "claude-sonnet-5-5"
TIMEOUT = 60
MAX_CHARS = 2000

Transport = Callable[[str, dict[str, str], dict[str, Any]], dict[str, Any]]

SYSTEM = (
    "You are a business analyst reviewing a change request. You get the sentence-level "
    "changes between two versions of a requirements document and the stories, tests and API "
    "endpoints a deterministic tool linked to them, with impact scores. Write 4 to 6 short "
    "plain-English bullet points: what the change set means for delivery, which items to "
    "update first and why, which links look doubtful, and what is missing (changes nothing "
    "covers). Do not invent numbers or items that are not in the data."
)


class LLMError(RuntimeError):
    pass


def detect_provider(explicit: str | None = None) -> str | None:
    if explicit and explicit != "auto":
        return explicit
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    if os.environ.get("OLLAMA_HOST"):
        return "ollama"
    return None


def build_payload(report: Report) -> dict[str, Any]:
    """The exact data sent to the model."""
    by_id = {c.cid: c for c in report.changes}
    return {
        "finding": report.title,
        "blast_radius": report.blast, "rating": report.rating,
        "changes": [{"id": c.cid, "requirement_ids": c.ids, "kind": c.kind, "old": c.old,
                     "new": c.new, "reasons": c.reasons, "size": round(c.magnitude, 2)}
                    for c in report.changes if not c.prose],
        "affected": [{"kind": i.item.kind, "key": i.item.key, "title": i.item.title,
                      "impact": round(i.score, 2), "stale_values": i.stale,
                      "links": [{"change": (by_id[lk.change].ids or [lk.change])[0],
                                 "method": lk.method, "evidence": lk.evidence}
                                for lk in i.links[:3]]} for i in report.impacts[:60]],
        "uncovered": [c.cid for c in report.orphans],
    }


def _check_url(url: str) -> None:
    u = urlparse(url)
    local = u.hostname in ("localhost", "127.0.0.1", "::1")
    if u.scheme != "https" and not (u.scheme == "http" and local):
        raise LLMError(f"refusing non-HTTPS endpoint: {url} (http is allowed for localhost only)")


def _http_post(url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
    _check_url(url)
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",  # noqa: S310 (scheme checked)
                                 headers={"content-type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:  # noqa: S310
            return json.loads(resp.read(5 * 1024 * 1024).decode("utf-8"))
    except Exception as exc:  # network, HTTP or JSON errors; never echo headers (keys)
        raise LLMError(f"LLM request failed: {type(exc).__name__}: {exc}") from None


def request(provider: str, model: str | None, prompt: str,
            transport: Transport | None = None) -> tuple[str, str]:
    """Send the prompt; return (reply text, model used)."""
    post = transport or _http_post
    env_model = os.environ.get("CHANGE_IMPACT_MODEL")
    if provider == "anthropic":
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise LLMError("ANTHROPIC_API_KEY is not set")
        model = model or env_model or DEFAULT_ANTHROPIC_MODEL
        resp = post("https://api.anthropic.com/v1/messages",
                    {"x-api-key": key, "anthropic-version": "2023-06-01"},
                    {"model": model, "max_tokens": 900, "system": SYSTEM,
                     "messages": [{"role": "user", "content": prompt}]})
        text = "".join(b.get("text", "") for b in resp.get("content", []) if isinstance(b, dict))
        return text, model
    if provider == "openai":
        key = os.environ.get("OPENAI_API_KEY")
        if not key:
            raise LLMError("OPENAI_API_KEY is not set")
        model = model or env_model or os.environ.get("OPENAI_MODEL")
        if not model:
            raise LLMError("set --model, CHANGE_IMPACT_MODEL or OPENAI_MODEL for openai")
        base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        resp = post(f"{base}/chat/completions", {"authorization": f"Bearer {key}"},
                    {"model": model, "temperature": 0,
                     "messages": [{"role": "system", "content": SYSTEM},
                                  {"role": "user", "content": prompt}]})
        return resp["choices"][0]["message"]["content"], model
    if provider == "ollama":
        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
        if "://" not in host:
            host = "http://" + host
        model = model or env_model or os.environ.get("OLLAMA_MODEL")
        if not model:
            raise LLMError("set --model, CHANGE_IMPACT_MODEL or OLLAMA_MODEL for ollama")
        resp = post(f"{host}/api/chat", {},
                    {"model": model, "stream": False, "options": {"temperature": 0},
                     "messages": [{"role": "system", "content": SYSTEM},
                                  {"role": "user", "content": prompt}]})
        return resp["message"]["content"], model
    raise LLMError(f"unknown provider: {provider}")


def clean(text: str) -> str:
    """Plain text only, capped. The renderers escape it again on output."""
    text = "".join(ch for ch in text if ch == "\n" or ch >= " ").strip()
    if len(text) > MAX_CHARS:
        text = text[: MAX_CHARS - 1].rstrip() + "…"
    return text


def apply_llm(report: Report, provider: str | None, model: str | None = None,
              transport: Transport | None = None,
              notify: Callable[[str], None] | None = None) -> None:
    provider = detect_provider(provider)
    if not provider:
        raise LLMError("--llm needs ANTHROPIC_API_KEY, OPENAI_API_KEY or OLLAMA_HOST")
    if not report.changes:
        report.llm_note = "LLM commentary: no changes, nothing sent."
        return
    payload = build_payload(report)
    say = notify or (lambda msg: print(msg, file=sys.stderr))
    say(f"change-impact: sending the changed sentences and the keys and titles of affected "
        f"items to {provider} (no descriptions, test bodies or unaffected items).")
    prompt = "Change set:\n" + json.dumps(payload, ensure_ascii=False, indent=1)
    text, used = request(provider, model, prompt, transport)
    report.llm_commentary = clean(text)
    report.llm_note = (f"Commentary written by an LLM ({provider}, {used}) from the changed "
                       "sentences and affected item titles. Every score above is deterministic.")
