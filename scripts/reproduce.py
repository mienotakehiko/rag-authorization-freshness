#!/usr/bin/env python3
"""Rerun the recorded Tamarin jobs and compare verdicts and step counts.

Usage:
  python3 scripts/reproduce.py --list
  python3 scripts/reproduce.py --quick                 # jobs recorded under 5 s
  python3 scripts/reproduce.py --job A_between B_between
  python3 scripts/reproduce.py --family combined_replay
  python3 scripts/reproduce.py --all                   # every job with a verdict
  python3 scripts/reproduce.py --all --include-timeouts

Jobs, options, budgets and reference outcomes are read from metadata/jobs.tsv,
which was compiled from the run records under results/.  The Tamarin
executable is taken from --tamarin, else from the environment variable
TAMARIN, else from PATH (tamarin-prover).  Logs are written to out/reproduce/.

A job agrees with the record when every recorded lemma has the same verdict.
Step counts are compared as well and reported separately, because they can
change between Tamarin versions while the verdict does not.
Jobs recorded as timeouts are skipped unless --include-timeouts is given; one
of them reached 50 GB of resident memory before it was stopped.
Memory is printed in GB with 1 GB = 2^30 bytes.
"""
import argparse
import csv
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SUMMARY = re.compile(r"^\s+(\w+) \((all-traces|exists-trace)\): (verified|falsified - found trace|analysis incomplete) \((\d+) steps\)\s*$")


def read_jobs():
    with (ROOT / "metadata" / "jobs.tsv").open(newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def parse_summary(text):
    """Return {lemma: (quantifier, verdict, steps)} from the final summary of a Tamarin log."""
    tail = text.rsplit("summary of summaries:", 1)
    if len(tail) != 2:
        return {}
    found = {}
    for line in tail[1].splitlines():
        m = SUMMARY.match(line)
        if m and m[3] != "analysis incomplete":
            found[m[1]] = (m[2], m[3].split(" ")[0], int(m[4]))
    return found


def expected(job):
    out = {}
    for item in filter(None, job["expect"].split(";")):
        lemma, quantifier, verdict, steps = item.split(":")
        out[lemma] = (quantifier, verdict, int(steps))
    return out


def run(job, tamarin, outdir):
    theory = ROOT / job["theory"]
    cmd = [tamarin] + shlex.split(job["tamarin_args"]) + [str(theory)]
    budget = int(job["budget_s"])
    env = dict(os.environ, LC_ALL="C.UTF-8")     # Tamarin prints non-ASCII symbols
    target = outdir / job["job"]
    target.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    with (target / "proof.log").open("w") as log:
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=env, start_new_session=True)
        try:
            rc = proc.wait(timeout=budget)
            timed_out = False
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(proc.pid, 15)
                proc.wait(timeout=30)
            except (subprocess.TimeoutExpired, ProcessLookupError):
                try:
                    os.killpg(proc.pid, 9)
                except ProcessLookupError:
                    pass
                proc.wait()
            rc = 124
    wall = time.monotonic() - start
    text = (target / "proof.log").read_text(errors="replace")
    wellformed = "wellformedness checks failed" not in text
    return rc, timed_out, wall, parse_summary(text), wellformed


def judge(job, rc, timed_out, observed, wellformed):
    want = expected(job)
    if job["expect_status"] == "TIMEOUT":
        return ("TIMEOUT as recorded" if timed_out else "DIFFERS: the record is a timeout"), ""
    if timed_out:
        return "TIMEOUT (the record has a verdict)", ""
    if rc != 0 or not wellformed:
        return f"ERROR (exit status {rc}{'' if wellformed else ', well-formedness warning'})", ""
    verdicts = all(observed.get(k, ("", "", -1))[:2] == v[:2] for k, v in want.items())
    steps = all(observed.get(k, ("", "", -1))[2] == v[2] for k, v in want.items())
    detail = "; ".join(f"{k}: {observed[k][1]} ({observed[k][2]} steps)" if k in observed else f"{k}: no verdict" for k in want)
    if not verdicts:
        return "DIFFERS", detail
    return ("AGREES" if steps else "AGREES in verdict, step count differs"), detail


def main():
    ap = argparse.ArgumentParser(description="Rerun the recorded Tamarin jobs.")
    ap.add_argument("--list", action="store_true", help="list the jobs and exit")
    ap.add_argument("--all", action="store_true", help="every job that has a recorded verdict")
    ap.add_argument("--quick", action="store_true", help="jobs recorded under 5 seconds")
    ap.add_argument("--job", nargs="+", default=[], help="job names")
    ap.add_argument("--family", nargs="+", default=[], help="result families")
    ap.add_argument("--include-timeouts", action="store_true", help="also rerun jobs recorded as timeouts")
    ap.add_argument("--tamarin", default=os.environ.get("TAMARIN") or "tamarin-prover")
    ap.add_argument("--out", default=str(ROOT / "out" / "reproduce"))
    args = ap.parse_args()
    jobs = read_jobs()
    if args.list:
        for j in jobs:
            print(f"{j['job']:22s} {j['family']:22s} {j['expect_status']:8s} {float(j['ref_wall_s']):8.1f} s {float(j['ref_maxrss_gb']):6.2f} GB  {j['theory']}  {j['tamarin_args']}")
        return 0
    unknown = [n for n in args.job if n not in {j["job"] for j in jobs}]
    if unknown:
        ap.error("unknown job: " + ", ".join(unknown))
    chosen = [j for j in jobs if j["job"] in args.job or j["family"] in args.family
              or (args.all and (j["expect_status"] == "MATCH" or args.include_timeouts))
              or (args.quick and j["expect_status"] == "MATCH" and float(j["ref_wall_s"]) < 5)]
    if not args.include_timeouts:
        skipped = [j["job"] for j in chosen if j["expect_status"] == "TIMEOUT"]
        chosen = [j for j in chosen if j["expect_status"] != "TIMEOUT"]
        if skipped:
            print("skipped (recorded as timeouts; use --include-timeouts):", ", ".join(skipped))
    if not chosen:
        ap.error("no job selected; use --list, --quick, --all, --job or --family")
    tamarin = shutil.which(args.tamarin)
    if not tamarin:
        ap.error(f"Tamarin executable not found: {args.tamarin}")
    outdir = Path(args.out)
    bad = 0
    for j in chosen:
        print(f"{j['job']}: {j['tamarin_args']} {j['theory']}  (budget {j['budget_s']} s, recorded {float(j['ref_wall_s']):.1f} s, {float(j['ref_maxrss_gb']):.2f} GB)", flush=True)
        rc, timed_out, wall, observed, wellformed = run(j, tamarin, outdir)
        verdict, detail = judge(j, rc, timed_out, observed, wellformed)
        bad += not verdict.startswith(("AGREES", "TIMEOUT as recorded"))
        print(f"  -> {verdict}  [{wall:.1f} s]  {detail}", flush=True)
    print(f"{len(chosen) - bad} of {len(chosen)} jobs agree with the record; logs in {outdir}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
