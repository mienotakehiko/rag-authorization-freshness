"""Run deterministic synthetic RAG histories, with a separate observer process."""
import argparse
import csv
from datetime import datetime, timezone
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parent


class Generator:
    def __init__(self, worker, emit):
        self.worker = worker
        self.emit = emit

    def receive(self, fragments):
        self.emit("generator", "receive", worker=self.worker, ids=list(fragments))


def simulate(case, mode, path, rekey):
    request = "/".join((case["case"], path, str(rekey)))
    user = "user1"
    events = []
    epoch = 0
    version = 0
    available = True
    policy = {"A": True, "B": True}

    def emit(actor, kind, **fields):
        events.append(dict(seq=len(events) + 1, actor=actor, event=kind,
                           request=request, user=user, policy_version=version,
                           epoch=epoch, **fields))

    def change():
        nonlocal available, version
        if case["change"] == "down":
            available = False
            emit("policy", "unavailable")
        else:
            version += 1
            policy[case["change"]] = False
            emit("policy", "revoke", fragment=case["change"])

    emit("policy", "initial", allowed=["A", "B"])
    selected = tuple(f for f in ("A", "B") if policy[f])
    emit("retriever", "select", ids=list(selected))
    transit = {}
    cache = {}
    for worker in ("W1", "W2"):
        transit[worker] = tuple(selected)
        emit("delivery", "deliver", worker=worker, ids=list(transit[worker]))
        if path == "cache":
            cache[worker] = transit.pop(worker)
            emit("worker", "store", worker=worker, ids=list(cache[worker]))
    if rekey:
        epoch += 1
        emit("transport", "epoch_change")
    if case["when"] == "before":
        change()
    for worker in ("W1", "W2"):
        if path == "cache":
            candidates = cache.pop(worker)
            emit("worker", "load", worker=worker, ids=list(candidates))
        else:
            candidates = transit.pop(worker)
        emit("scheduler", "attempt", worker=worker)
        # No callback can change the authority state during this transition.
        if mode == "A":
            accepted, reason = candidates, "search_snapshot"
        elif not available:
            accepted, reason = (), "authority_unavailable"
        else:
            accepted = tuple(f for f in candidates if policy[f])
            reason = "current_policy"
        emit("gate", "decision", worker=worker, decision=("pass" if accepted else "deny"),
             reason=reason, ids=list(accepted))
        if accepted:
            Generator(worker, emit).receive(accepted)
        emit("scheduler", "finished", worker=worker)
        if worker == "W1" and case["when"] == "between":
            change()
    if case["when"] == "after":
        change()
    return dict(case=case["case"], mode=mode, path=path, rekey=rekey, events=events)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    (out / "status.txt").write_text("RUNNING\n")
    files = ["run_q.py", "audit_q.py", "scenarios.csv"]
    meta = dict(start_utc=datetime.now(timezone.utc).isoformat(), python=sys.version,
                platform=platform.platform(), argv=sys.argv, model="rag-q-1",
                sha256={f: sha256((ROOT / f).read_bytes()).hexdigest() for f in files})
    (out / "environment.json").write_text(json.dumps(meta, indent=2) + "\n")
    with (ROOT / "scenarios.csv").open(newline="") as src:
        cases = list(csv.DictReader(src))
    (out / "scenarios.csv").write_bytes((ROOT / "scenarios.csv").read_bytes())
    with (out / "traces.jsonl").open("w") as file:
        for case, mode, path, rekey in product(cases, "AB", ("cache", "direct"), (0, 1)):
            row = simulate(case, mode, path, rekey)
            file.write(json.dumps(row, separators=(",", ":")) + "\n")
    result = subprocess.run([sys.executable, str(ROOT / "audit_q.py"), str(out)],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    (out / "audit.log").write_text(result.stdout)
    (out / "exitcode.txt").write_text(str(result.returncode) + "\n")
    (out / "status.txt").write_text("PASS\n" if result.returncode == 0 else "FAIL\n")
    print(result.stdout, end="")
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
