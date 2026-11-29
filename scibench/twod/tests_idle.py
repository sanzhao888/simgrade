"""idle_cause (lead rule 2026-10-16, pucker's reading 34eee5d). Run from the repo root: python3 -m scibench.twod.tests_idle"""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.getcwd())
from scibench.twod import agent


def mk(events, orlog=None):
    d = tempfile.mkdtemp()
    with open(os.path.join(d, "stream.jsonl"), "w") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")
    if orlog is not None:
        with open(os.path.join(d, "openrouter.jsonl"), "w") as f:
            for st in orlog:
                f.write(json.dumps({"status": st, "gen_ids": []}) + "\n")
    return d


A = lambda *kinds: {"type": "assistant", "message": {"content": [{"type": k} for k in kinds], "stop_reason": None}}
U = {"type": "user", "message": {"content": [{"type": "tool_result"}]}}
SYS = {"type": "system", "subtype": "thinking_tokens"}
CASES = {  # name: (events, proxy statuses, expected cause)
    "trailing_text": ([A("tool_use"), U, A("text"), SYS], None, "response_incomplete"),
    "trailing_thinking": ([A("tool_use"), U, A("thinking")], None, "response_incomplete"),
    "tool_result_last": ([A("tool_use"), U, SYS, SYS], None, "api_pending"),
    "tool_use_last": ([A("thinking"), A("text", "tool_use"), {"type": "tool_progress"}], None, "tool_running"),
    "error_result": ([A("tool_use"), U, {"type": "result", "is_error": True}], None, "api_error"),
    "proxy_502": ([A("tool_use"), U, A("tool_use")], [200, 200, 502], "api_error"),
    "no_response": ([SYS], None, "api_pending"),
}
bad = {}
for k, (ev, orl, want) in CASES.items():
    got = agent.idle_cause(mk(ev, orl))[0]
    if got != want:
        bad[k] = (got, want)
assert not bad, bad
print(f"idle_cause: {len(CASES)}/{len(CASES)} cases classified as expected")
