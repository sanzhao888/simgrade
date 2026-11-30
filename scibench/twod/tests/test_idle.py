"""Why a 2D trial went idle: scibench.twod.agent.idle_cause against hand-made event streams.

Rule: lit/idle_abort_rule.json. PYTHONPATH=. uv run pytest -q scibench/twod/tests/test_idle.py
"""

import json
import os

import pytest

from scibench.twod import agent


def _A(*kinds):
    return {"type": "assistant", "message": {"content": [{"type": k} for k in kinds], "stop_reason": None}}


U = {"type": "user", "message": {"content": [{"type": "tool_result"}]}}
SYS = {"type": "system", "subtype": "thinking_tokens"}
CASES = {  # name: (events, proxy statuses, expected cause)
    "trailing_text": ([_A("tool_use"), U, _A("text"), SYS], None, "response_incomplete"),
    "trailing_thinking": ([_A("tool_use"), U, _A("thinking")], None, "response_incomplete"),
    "tool_result_last": ([_A("tool_use"), U, SYS, SYS], None, "api_pending"),
    "tool_use_last": ([_A("thinking"), _A("text", "tool_use"), {"type": "tool_progress"}], None, "tool_running"),
    "error_result": ([_A("tool_use"), U, {"type": "result", "is_error": True}], None, "api_error"),
    "proxy_502": ([_A("tool_use"), U, _A("tool_use")], [200, 200, 502], "api_error"),
    "no_response": ([SYS], None, "api_pending"),
}


@pytest.mark.parametrize("name", sorted(CASES))
def test_idle_cause(name, tmp_path):
    events, orlog, want = CASES[name]
    with open(os.path.join(tmp_path, "stream.jsonl"), "w") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")
    if orlog is not None:
        with open(os.path.join(tmp_path, "openrouter.jsonl"), "w") as f:
            for st in orlog:
                f.write(json.dumps({"status": st, "gen_ids": []}) + "\n")
    assert agent.idle_cause(str(tmp_path))[0] == want
