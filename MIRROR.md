# About this repository

This repository mirrors **Headroom dataset v1.3.0**, published on Zenodo:
[10.5281/zenodo.24333433](https://doi.org/10.5281/zenodo.24333433) (all versions:
[10.5281/zenodo.23251532](https://doi.org/10.5281/zenodo.23251532)). The Zenodo record is the
version of record; cite it, not this repository. See `README.md` and `DATASHEET.md`. Earlier
versions are earlier commits, each with its own tag (`v1.2.0`, `v1.3.0`).

**Every file here is byte-identical to the Zenodo release**, except three that the release does not
contain: this note, `.gitattributes` (`* -text`, so Git never rewrites line endings and the
checksums hold on every platform) and `.gitignore` (added 2026-12-10, so the Python caches that
running the tests creates stay out of Git). To check, from this folder:

```
sha256sum -c --ignore-missing SHA256SUMS
```

Three files of the Zenodo release are left out, because they only check documents of the
author's private development repository that are not distributed, and they fail without them:

- `analysis/verify_citations.py` and `analysis/test_verify_citations.py`, a citation checker for
  the project's working documents;
- `analysis/test_repo_conventions.py`, a check on the private repository's own notes.

`SHA256SUMS` still lists them, which is why the command above uses `--ignore-missing`. They are in
the Zenodo zip for anyone who wants them.

## Tests that fail outside the development repository

The release leaves out test fixtures, raw profile stores and transcripts, and replaces GPU UUIDs
and Windows PC names with fixed labels. Twelve of the 47 `analysis/test_*.py` files here therefore
fail when run from this folder (checked 2026-11-17 in this tree, on Windows with Python 3.12.10).
The data and the scorers do not depend on them. The cause seen in each:

| test | cause |
|---|---|
| `test_audit_claims.py` | stability-run protocol files are not distributed |
| `test_bench_app.py` | several causes, including a working document that is not distributed |
| `test_build_section24.py`, `test_build_section25.py` | the bench catalog validator requires a real GPU UUID, and the release holds a label |
| `test_decode_profiles.py` | raw Afterburner profile stores are not distributed |
| `test_kit_dependencies.py` | a working document that is not distributed |
| `test_paper_uncertainty.py` | needs a Git checkout of the development repository |
| `test_read_live_curve.py` | a binary curve fixture is not distributed |
| `test_score_rerun15.py` | the module it tests is not distributed |
| `test_score_section24.py` | fixture CSVs are not distributed |
| `test_section25_rungs.py` | the rung-specification generator is not distributed |
| `test_write_profile.py` | the profile snapshot fixture is not distributed |

The other 35 pass.

### Checked again on Linux, 2026-12-10

Run from a fresh clone of this repository with Python 3.13 on Linux, one file at a time, **9 of the 52
test files fail** (47 under `analysis/`, 5 under `analysis/models/`). The table above was a Windows
check of `analysis/` only, and it differs from Linux in both directions:

- **It misses one:** `analysis/models/test_predict_from_curve.py` fails because it reads a raw
  Afterburner profile store (rung-B snapshot), which the release does not include.
- **Three listed failures do not fail on Linux:** `test_build_section24.py` and
  `test_build_section25.py` pass, and `test_kit_dependencies.py` declares a skip (no PowerShell).
  `test_bench_app.py` exits 0 without asserting anything.

The other failures are as listed: `test_audit_claims.py`, `test_decode_profiles.py`,
`test_paper_uncertainty.py`, `test_read_live_curve.py`, `test_score_rerun15.py`,
`test_score_section24.py`, `test_section25_rungs.py` and `test_write_profile.py`. The checksums
pass (`sha256sum -c --ignore-missing --quiet SHA256SUMS` exits 0).

The development repository now checks every future release copy for this before it is published,
with a written list of the failures it expects and why, so that the next version can run more of
its own tests.

