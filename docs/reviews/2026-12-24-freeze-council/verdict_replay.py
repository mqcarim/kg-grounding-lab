"""D-034 verdict test: every first and final query of kg_sparql 07, through the bundle's checker, gets the
same pass or fail and the same check names as recorded. Prints counts only."""

import json
import sys
from pathlib import Path

from kglab.eval import arms
from kglab.eval.cache import Cache

root = Path(sys.argv[1])  # the runs folder
run = "dev-tune-kg-sparql-qwen3-8b-07"
arm = arms.get("kg_sparql")
cache = Cache(root, run)
same = diff = 0
for p in sorted((root / run / "items").rglob("*.json")):
    item = json.loads(p.read_text(encoding="utf-8"))
    for step in item["steps"]:
        if step.get("stage") not in ("generate", "retry"):
            continue
        record = cache.get(step["address"])
        attempt = arm.attempt(record)
        got = (attempt.valid, sorted(f.check for f in attempt.failures))
        want = (step["valid"], sorted(f["check"] for f in step["failed"]))
        if got == want:
            same += 1
        else:
            diff += 1
            print("differs:", item["question_id"], item["repeat"], step["stage"], want, got)
print(f"queries replayed: {same + diff}; same verdict and checks: {same}; different: {diff}")
