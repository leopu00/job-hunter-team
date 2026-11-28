"""The read-only AGENTS script works on an existing image, without installing new skills."""
import ast
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest


def reader():
    source = (Path(__file__).resolve().parents[1] / "desktop/src-tauri/src/existing_team_agents.rs").read_text()
    embedded = source.split('const AGENTS_READ_PY: &str = r#"', 1)[1].split('"#;', 1)[0]
    tree = ast.parse(embedded)
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in ("pi_costs", "number", "usage")]
    scope = {"json": json}
    exec(compile(ast.Module(body=functions, type_ignores=[]), "agents-reader", "exec"), scope)
    return scope


@pytest.fixture
def snapshot(tmp_path, monkeypatch):
    monkeypatch.setenv("JHT_HOME", str(tmp_path))
    path = tmp_path / "logs/token-meter-state.json"
    path.parent.mkdir()
    return path


def put(path, cost, hours=5):
    path.write_text(json.dumps({"updated_at": datetime.now(timezone.utc).isoformat(), "window_hours": hours,
        "pi": {"agents": {"scout-1": {"cost": cost}}}}))


def test_existing_snapshot_cost_reaches_agent_usage_without_a_new_skill(snapshot):
    put(snapshot, 0.125)
    scope = reader()
    costs = scope["pi_costs"]()
    usage = scope["usage"]("SCOUT-1", {}, None, costs)
    assert usage["pi_cost_usd"] == 0.125 and usage["pi_cost_hours"] == 5
    assert usage["tokens_1h"] is None
    assert "pi_cost_usd" not in scope["usage"]("SCORER-1", {}, None, costs)


@pytest.mark.parametrize("cost", [float("nan"), float("inf"), True, "0.1", None])
def test_bad_cost_cannot_poison_the_agents_json_with_nan_or_infinity(snapshot, cost):
    put(snapshot, cost)
    scope = reader()
    usage = scope["usage"]("SCOUT-1", {}, None, scope["pi_costs"]())
    assert "pi_cost_usd" not in usage
    json.dumps(usage, allow_nan=False)


@pytest.mark.parametrize("hours", [float("nan"), float("inf"), 0, -1])
def test_bad_window_is_unknown(snapshot, hours):
    put(snapshot, 0.1, hours)
    assert reader()["pi_costs"]() is None


def test_unreadable_snapshot_is_unknown(snapshot):
    snapshot.write_text("{")
    assert reader()["pi_costs"]() is None
    snapshot.unlink()
    snapshot.symlink_to(snapshot.parent / "missing")
    assert reader()["pi_costs"]() is None
