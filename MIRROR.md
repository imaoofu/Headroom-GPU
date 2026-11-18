# About this repository

This repository mirrors **Headroom dataset v1.3.0**, published on Zenodo:
[10.5281/zenodo.24333433](https://doi.org/10.5281/zenodo.24333433) (all versions:
[10.5281/zenodo.23251532](https://doi.org/10.5281/zenodo.23251532)). The Zenodo record is the
version of record; cite it, not this repository. See `README.md` and `DATASHEET.md`. Earlier
versions are earlier commits, each with its own tag (`v1.2.0`, `v1.3.0`).

**Every file here is byte-identical to the Zenodo release**, except two that the release does not
contain: this note and `.gitattributes` (`* -text`, so Git never rewrites line endings and the
checksums hold on every platform). To check, from this folder:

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
