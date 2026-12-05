import json
import subprocess
import sys

from change_impact.cli import main
from change_impact.llm import LLMError, apply_llm, build_payload

from helpers import EXAMPLES, ROOT, example_report

ARGS = [str(EXAMPLES / "brd-v1.md"), str(EXAMPLES / "brd-v2.md"), "--stories",
        str(EXAMPLES / "stories.csv"), "--tests", str(EXAMPLES / "tests"), "--api",
        str(EXAMPLES / "openapi.yaml")]


def test_demo_runs(capsys):
    assert main(["--demo", "--no-color"]) == 0
    assert "6 requirement changes reach 25 of 38 items" in capsys.readouterr().out


def test_out_dir(tmp_path):
    assert main([*ARGS, "-q", "--out-dir", str(tmp_path)]) == 0
    for ext in ("html", "md", "json", "svg", "txt", "badge.md"):
        assert (tmp_path / f"impact.{ext}").is_file()


def test_gates(capsys):
    assert main([*ARGS, "-q", "--max-blast", "10"]) == 1
    assert main([*ARGS, "-q", "--max-direct", "100", "--max-blast", "90"]) == 0
    assert "gate failed" in capsys.readouterr().err


def test_usage_errors(tmp_path, capsys):
    assert main([]) == 2
    assert main([str(tmp_path / "nope.md"), str(tmp_path / "nope2.md")]) == 2
    assert main([*ARGS, "--min-impact", "2"]) == 2


def test_json_to_file(tmp_path):
    out = tmp_path / "r.json"
    assert main([*ARGS, "-f", "json", "-o", str(out)]) == 0
    assert json.loads(out.read_text())["tool"] == "change-impact"


def test_module_entry_point():
    r = subprocess.run([sys.executable, "-m", "change_impact", "--version"], capture_output=True,
                       text=True, cwd=ROOT, env={"PYTHONPATH": str(ROOT / "src")}, check=False)
    assert r.returncode == 0 and "0.1.0" in r.stdout


def test_demo_copy_matches_examples():
    demo = ROOT / "src" / "change_impact" / "demo"
    for name in ("brd-v1.md", "brd-v2.md", "stories.csv", "openapi.yaml"):
        assert (demo / name).read_text() == (EXAMPLES / name).read_text()


def test_llm_payload_and_transport(monkeypatch):
    r = example_report()
    p = build_payload(r)
    assert "description" not in json.dumps(p) and p["changes"]
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    seen = {}

    def fake(url, headers, body):
        seen["url"] = url
        return {"content": [{"type": "text", "text": "- update RET-102\x07"}]}

    apply_llm(r, "anthropic", transport=fake, notify=lambda m: None)
    assert seen["url"].startswith("https://") and r.llm_commentary == "- update RET-102"


def test_llm_needs_key(monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "OLLAMA_HOST"):
        monkeypatch.delenv(k, raising=False)
    try:
        apply_llm(example_report(), None)
    except LLMError:
        return
    raise AssertionError("expected LLMError")
