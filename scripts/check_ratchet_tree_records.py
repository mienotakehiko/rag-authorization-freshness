#!/usr/bin/env python3
"""Check the run records of the ratchet tree model without running Tamarin.

Usage:  python3 scripts/check_ratchet_tree_records.py

The script needs only Python 3. It checks that

  1. every file under results/ratchet_tree/ is listed in MANIFEST.tsv with
     its SHA-256, and that the digests which the sessions themselves wrote
     (artifacts_sha256.txt) are the original digests in the manifest;
  2. the model digest in each reproducibility_metadata.txt is the digest of
     theories/ratchet_tree/mls_ratchet_tree_semantic_final.spthy, and the
     digests in the table of the earlier versions are those of the files under
     theories/ratchet_tree/earlier_versions/;
  3. the final summary of every log has the verdict and the step count that
     metadata/jobs.tsv expects, after a successful well-formedness check;
  4. the tables (L2_repeat10.csv, L3_repeat10.csv, stage_headline_results.csv,
     stage3_repeat10.csv) agree with the logs and time files, and the means
     and standard deviations in the summaries follow from the tables.

Memory is printed in GB with 1 GB = 2^30 bytes. The records give the peak
resident set size in units of 1,024 bytes.
"""
import csv
import hashlib
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REC = ROOT / "results" / "ratchet_tree"
MODEL = ROOT / "theories" / "ratchet_tree" / "mls_ratchet_tree_semantic_final.spthy"
EARLIER = ROOT / "theories" / "ratchet_tree" / "earlier_versions"
SUMMARY = re.compile(r"^\s+(\w+) \((all-traces|exists-trace)\): (verified|falsified - found trace) \((\d+) steps\)\s*$")
WELLFORMED = "All wellformedness checks were successful."

failures = []
passed = 0


def check(condition, message):
    global passed
    if condition:
        passed += 1
    else:
        failures.append(message)
        print("FAIL ", message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def summary_of(path):
    """Return ({lemma: (quantifier, verdict, steps)}, wellformed) from a Tamarin log."""
    text = Path(path).read_text(errors="replace")
    tail = text.rsplit("summary of summaries:", 1)
    found = {}
    if len(tail) == 2:
        for line in tail[1].splitlines():
            m = SUMMARY.match(line)
            if m:
                found[m[1]] = (m[2], m[3].split(" ")[0], int(m[4]))
    return found, WELLFORMED in text


def expectations():
    out = {}
    with (ROOT / "metadata" / "jobs.tsv").open(newline="") as f:
        for job in csv.DictReader(f, delimiter="\t"):
            want = {}
            for item in filter(None, job["expect"].split(";")):
                lemma, quantifier, verdict, steps = item.split(":")
                want[lemma] = (quantifier, verdict, int(steps))
            out[job["job"]] = want
    return out


def key_values(path):
    out = {}
    for line in Path(path).read_text(errors="replace").splitlines():
        if "=" in line and not line.startswith(("-", " ", "\t")):
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def max_rss(path):
    m = re.search(r"Maximum resident set size \(kbytes\): (\d+)", Path(path).read_text(errors="replace"))
    return int(m[1]) if m else None


def manifest():
    rows = list(csv.DictReader((REC / "MANIFEST.tsv").open(newline=""), delimiter="\t"))
    listed = {r["path"] for r in rows}
    present = {p.relative_to(REC).as_posix() for p in REC.rglob("*")
               if p.is_file() and p.name not in ("MANIFEST.tsv", "README.md")}
    check(listed == present, f"MANIFEST.tsv lists exactly the files under results/ratchet_tree/ "
                             f"(missing {sorted(present - listed)[:3]}, extra {sorted(listed - present)[:3]})")
    for r in rows:
        check(sha(REC / r["path"]) == r["sha256_published"], f"SHA-256 of {r['path']}")
        check((r["sha256_published"] == r["sha256_original"]) == (r["normalized_lines"] == "0"),
              f"{r['path']}: published and original digests differ exactly when lines were normalized")
    original = {r["path"]: r["sha256_original"] for r in rows}
    agreed = 0
    for lst in sorted(REC.rglob("artifacts_sha256.txt")):
        folder = lst.parent.relative_to(REC).as_posix()
        for line in lst.read_text().splitlines():
            if not line.strip():
                continue
            digest, name = line.split(None, 1)
            rel = f"{folder}/{Path(name.strip()).name}"
            if rel in original:
                check(original[rel] == digest, f"digest written by the session for {rel}")
                agreed += 1
    print(f"ok    manifest: {len(rows)} files, {sum(r['normalized_lines'] != '0' for r in rows)} with normalized lines, "
          f"{agreed} original digests confirmed by the session lists")


def full_run(want):
    found, wellformed = summary_of(REC / "full" / "full_once.log")
    check(found == want["ratchet_tree_full"], "full run: nine verdicts and step counts as in metadata/jobs.tsv")
    check(wellformed, "full run: well-formedness check successful")
    check((REC / "full" / "full_once.exitcode").read_text().strip() == "0", "full run: exit status 0")
    meta = key_values(REC / "full" / "reproducibility_metadata.txt")
    check(meta.get("model_sha256") == sha(MODEL), "full run: model digest of the record is the digest of the theory file")
    post = key_values(REC / "full" / "postflight_integrity.txt")
    check(post.get("pre_model_sha256") == post.get("post_model_sha256") == sha(MODEL)
          and post.get("pre_binary_sha256") == post.get("post_binary_sha256") == meta.get("clean_binary_sha256"),
          "full run: model and executable unchanged between start and end")
    print("ok    full run:", ", ".join(f"{k} {v[1]} ({v[2]})" for k, v in found.items()))


def repeats(want):
    folder = REC / "repeat_L2_L3"
    meta = key_values(folder / "reproducibility_metadata.txt")
    check(meta.get("model_sha256") == sha(MODEL), "repeated runs: model digest of the record is the digest of the theory file")
    for tag, job in (("L2", "ratchet_tree_L2"), ("L3", "ratchet_tree_L3")):
        (lemma, (_, verdict, steps)), = want[job].items()
        rows = list(csv.DictReader((folder / f"{tag}_repeat10.csv").open(newline="")))
        check(len(rows) == 10, f"{tag}: ten rows in the table")
        for r in rows:
            found, wellformed = summary_of(folder / f"{tag}_run_{r['rep']}.log")
            check(found == {lemma: want[job][lemma]} and wellformed, f"{tag} run {r['rep']}: {lemma} {verdict} in {steps} steps")
            check((r["verdict"], int(r["steps"]), r["exit_code"], r["warnings"]) == (verdict, steps, "0", "clean"),
                  f"{tag} run {r['rep']}: table row agrees with the log")
            wall, rss = (folder / f"{tag}_run_{r['rep']}.time").read_text().split()
            check(float(wall) == float(r["wall_seconds"]) and rss == r["max_rss_kb"], f"{tag} run {r['rep']}: table row agrees with the time file")
        wall = [float(r["wall_seconds"]) for r in rows]
        rss = [int(r["max_rss_kb"]) for r in rows]
        text = (folder / f"{tag}_repeat10_summary.txt").read_text()
        stated = {k: float(v) for k, v in re.findall(r"^(Wall mean|Wall stdev|RSS mean KB): ([\d.]+)$", text, re.M)}
        check(abs(stated["Wall mean"] - statistics.mean(wall)) < 1e-5 and abs(stated["Wall stdev"] - statistics.stdev(wall)) < 1e-5
              and abs(stated["RSS mean KB"] - statistics.mean(rss)) < 0.06, f"{tag}: mean and standard deviation of the summary follow from the table")
        print(f"ok    {tag}: 10 runs, {lemma} {verdict} ({steps} steps) every time, wall time mean {statistics.mean(wall):.3f} s, "
              f"sample standard deviation {statistics.stdev(wall):.3f} s, mean peak memory {statistics.mean(rss) / 1048576:.2f} GB")


def earlier_versions(want):
    folder = REC / "earlier_versions"
    rows = list(csv.DictReader((folder / "stage_headline_results.csv").open(newline="")))
    check(len(rows) == 9, "earlier versions: nine rows in the table")
    for r in rows:
        name = Path(r["theory"]).name
        final = r["stage"] == "stage7_v2"
        theory = MODEL if final else EARLIER / name
        job = "ratchet_tree_L3" if final else "earlier_" + r["stage"]
        check(theory.is_file() and sha(theory) == r["theory_sha256"], f"{r['stage']}: digest in the table is the digest of {theory.relative_to(ROOT)}")
        found, wellformed = summary_of(folder / f"{r['stage']}.log")
        check(found == want[job] and wellformed, f"{r['stage']}: verdict and step count as in metadata/jobs.tsv")
        (lemma, (_, verdict, steps)), = want[job].items()
        check((r["lemma"], r["expected"], r["observed"], int(r["steps"]), r["exit_code"], r["wellformedness"], r["warnings"])
              == (lemma, verdict, verdict, steps, "0", "successful", "clean"), f"{r['stage']}: table row agrees with the log")
        check(max_rss(folder / f"{r['stage']}.time.txt") == int(r["max_rss_kb"]), f"{r['stage']}: table row agrees with the time file")
        print(f"ok    {r['stage']:10s} {lemma:28s} {verdict:9s} {steps:>5d} steps   {theory.relative_to(ROOT)}")
    post = key_values(folder / "postflight_integrity.txt")
    check(post.get("mismatches_or_nonclean_runs") == "0" and post.get("pre_final_model_sha256") == post.get("post_final_model_sha256") == sha(MODEL),
          "earlier versions: no mismatch and final model unchanged in the session record")
    sub = folder / "stage3_monotonic_repeat10"
    rows = list(csv.DictReader((sub / "stage3_repeat10.csv").open(newline="")))
    check(len(rows) == 10, "stage3 repeat: ten rows in the table")
    for r in rows:
        found, wellformed = summary_of(sub / f"stage3_run_{r['rep']}.log")
        check(found == want["earlier_stage3"] and wellformed, f"stage3 repeat {r['rep']}: verdict and step count")
        check(float((sub / f"stage3_run_{r['rep']}.monotonic.txt").read_text()) == float(r["monotonic_wall_seconds"]),
              f"stage3 repeat {r['rep']}: table row agrees with the monotonic time file")
    wall = [float(r["monotonic_wall_seconds"]) for r in rows]
    stated = float(re.search(r"^Monotonic wall mean: ([\d.]+)$", (sub / "stage3_repeat10_summary.txt").read_text(), re.M)[1])
    check(abs(stated - statistics.mean(wall)) < 1e-5, "stage3 repeat: mean of the summary follows from the table")
    print(f"ok    stage3 repeat: 10 runs, wall time mean {statistics.mean(wall):.3f} s on a monotonic clock")


def main():
    want = expectations()
    manifest()
    full_run(want)
    repeats(want)
    earlier_versions(want)
    print(f"{passed} checks passed, {len(failures)} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
