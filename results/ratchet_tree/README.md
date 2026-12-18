# Run records of the ratchet tree model

Records of the Tamarin runs on
`theories/ratchet_tree/mls_ratchet_tree_semantic_final.spthy` and on its
earlier versions. All runs used the clean build of Tamarin 1.12.0 with the
SHA-256 `39cfd71ce7cd9028badbcf22729c807a78040ebc9665207d52f140994bf596a0`
and Maude 3.5.1, the executable of every run in `results/summary.tsv`. The
machine is the one in `metadata/environment.json`. The records of the full
run and of the repeated runs show 50 GB of memory and a WSL2 kernel of
version 5.15 for it. The session of the earlier versions recorded the
executable and the digests of the theories only. `full/`, `repeat_L2_L3/`
and `earlier_versions/` each have the `reproducibility_metadata.txt` and the
`postflight_integrity.txt` that their session wrote.

| Folder | Runs | Date (UTC) | Outcome |
|---|---|---|---|
| `full/` | all nine lemmas in one run (`--prove`) | 21 August 2026 | nine verdicts as in the table of the top-level README, processing time 475.65 s, elapsed 7 min 56.26 s, peak memory 11.53 GB, exit status 0 |
| `repeat_L2_L3/` | ten runs of `L2_forward_secrecy` and ten runs of `L3_post_compromise_security` | 21 August 2026 | same verdict and step count in every run; wall time mean 54.74 s (sample standard deviation 2.94) and 212.16 s (7.91) |
| `earlier_versions/` | one lemma on each of the eight earlier versions and on the final model | 22 August 2026 | every verdict as expected; see `theories/ratchet_tree/earlier_versions/README.md` |
| `earlier_versions/stage3_monotonic_repeat10/` | ten runs of `L3_post_compromise_security` on `stage3_private_pcs.spthy`, timed with a monotonic clock | after the session above; the record has no date | verified in 18 steps every time, wall time mean 1.34 s |

Memory: the records give the peak resident set size in units of 1,024 bytes
(`kbytes` in the output of `/usr/bin/time`, `max_rss_kb` in the tables). The
summaries of the repeated runs also print it as `MiB`, which is 2^20 bytes.
This README and the manuscript convert to GB with 1 GB = 2^30 bytes.

## Files

* `full/full_once.log` is the Tamarin output, `full_once.time.txt` the output
  of `/usr/bin/time -v` and `full_once.exitcode` the exit status.
* `repeat_L2_L3/L2_run_N.log` and `L3_run_N.log` are the Tamarin outputs.
  Each `.time` file has the wall time in seconds and the peak resident set
  size. `L2_repeat10.csv` and `L3_repeat10.csv` have one row per run, and
  the two summary files give mean, median and sample standard deviation.
* `earlier_versions/stageN.log` and `stageN.time.txt` are the Tamarin output
  and the output of `/usr/bin/time -v` for each earlier version, and
  `stage_headline_results.csv` has one row per version. `console.log` is
  what the session printed.
* `artifacts_sha256.txt` in each folder is the list of SHA-256 values that
  the session wrote for its files when it ended.

## Paths in the records

The runs were made in a local working directory and not in a checkout of
this repository, so the logs name the theory files by other paths.

| Path in the records | File in this repository |
|---|---|
| `mls_ratchet_tree_semantic_final.spthy` | `theories/ratchet_tree/mls_ratchet_tree_semantic_final.spthy` |
| `theories/stages/<file>.spthy` | `theories/ratchet_tree/earlier_versions/<file>.spthy` |
| `theories/stages/stage7_v2_copath_pcs.spthy` | `theories/ratchet_tree/mls_ratchet_tree_semantic_final.spthy` (same SHA-256) |

In 10 files the absolute path of that working directory was
replaced by the placeholder `<RUN_DIR>` (94 lines in total). In two of
these files the placeholder `<HOST>` also replaces the host name of the
machine (one line each). No other byte of any record differs from the
original. `MANIFEST.tsv` lists
every file with the SHA-256 of the file here, the SHA-256 of the original
and the number of lines with a replacement. For 75 files the
original SHA-256 is also in the `artifacts_sha256.txt` of the session, and
the two values agree. The author keeps the original files.
The lists also name 7 auxiliary files of the sessions (version
outputs, a copy of the model digest and one console log) that are not part
of the records here.

## Notes

* `earlier_versions/stage3.time.txt` and `earlier_versions/stage3.log`
  record a negative elapsed time (`0:-2.41` and `-1.62s`), because the clock
  of the WSL host was adjusted during that run. Verdict, step count and exit
  status are unaffected. The ten runs under
  `earlier_versions/stage3_monotonic_repeat10/` measure the wall time of the
  same job with a monotonic clock.
* `earlier_versions/reproducibility_metadata.txt` and
  `earlier_versions/console.log` call the eight earlier versions and the
  final model the nine stages.
* The paths `/home/mieno/tamarin-clean-1.12.0/...` in the records are the
  location of the executable on the machine of the author.

## Check

```
python3 scripts/check_ratchet_tree_records.py
```

compares the manifest, the logs, the tables and the summaries with one
another and with `metadata/jobs.tsv`. It does not run Tamarin.
