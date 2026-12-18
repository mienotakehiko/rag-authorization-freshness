# Provenance

The files in this folder are the runner scripts, job definitions and input
manifests of the three measurement kits, as they were used. They are kept so
that the hashes in the run records can be checked: `runner_sha256` in a
`launch.json` is the SHA-256 of the `measure.py` that started the run, and
`model_sha256` is the SHA-256 of the theory.

| Folder | Runs started with it | Records under `results/` |
|---|---|---|
| `ch8/` | split gate, direct queries with heuristic `S`, guided queries, invariant proofs (7 December 2026) | `authorization_only/`, `combined_direct/`, `combined_guided/`, `combined_invariants/` |
| `e3/` | replay theories for the normal schedule and for revocation before both inputs (7 December 2026) | `combined_replay/{A,B}_{normal,revoked}` |
| `e4/` | replay theories for the other two schedules, `Q_available` on the split gate, clean-build runs of the baseline theory (8 December 2026) | `combined_replay/{A,B}_{between,offline}`, `authorization_only/split_available`, `combined_secrecy/` |

The scripts expect the folder layout of their kit (`base/`, `models/`,
`reference/`), not the layout of this repository. To rerun a job here, use
`scripts/reproduce.py`, which runs Tamarin with the same options.
The run records contain absolute paths of the machine on which the runs
were made.

The runs under `results/ratchet_tree/` were started by shell wrappers that
are not part of this repository. The metadata that those sessions wrote
(`reproducibility_metadata.txt`, `postflight_integrity.txt`,
`artifacts_sha256.txt`) is stored with the records, and
`results/ratchet_tree/README.md` describes it.
