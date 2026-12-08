import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("eae_guard", ROOT / "tools" / "hooks" / "guard.py")
guard = importlib.util.module_from_spec(spec)
assert spec.loader
spec.loader.exec_module(guard)
check = guard.check


def edit(path: str, text: str = "x") -> dict:
    return {"tool_name": "Edit", "tool_input": {"file_path": str(ROOT / path), "new_string": text}}


def test_generated_and_frozen_files():
    assert "generated" in (check(edit("README.md")) or "")
    assert "held-out" in (check(edit("results/heldout.json")) or "")
    assert check(edit("docs/README.template.md")) is None


def test_read_only_agents_stay_read_only():
    assert "read-only" in (check(edit("configs/platform.yml", "  eus-triage: [directory.read, kb.search, app.grant.entitled]")) or "")
    assert check(edit("configs/platform.yml", "  eus-triage: [directory.read, kb.search]")) is None


def test_ticket_text_is_not_logged():
    assert "ticket text" in (check(edit("src/eae/service/app.py", 'log.info("got %s", t.text)')) or "")
    assert check(edit("src/eae/service/app.py", 'log.info("ticket %s %s", t.ticket_id, state)')) is None


def test_shell_rules():
    assert check({"tool_name": "Bash", "tool_input": {"command": "curl https://example.com"}})
    assert check({"tool_name": "Bash", "tool_input": {"command": "uv run eae heldout"}})
    assert check({"tool_name": "Bash", "tool_input": {"command": "uv run pytest -q"}}) is None
