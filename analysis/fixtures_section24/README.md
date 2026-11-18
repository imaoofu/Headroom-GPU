# Synthetic section 24 fixtures

These CSVs are artificial; their throughput curves are triangles and their driver is
SYNTHETIC. No hardware was queried. `make_session.create()` assembles the eight named
cases from `cases.json` in a temporary directory. The CSV column layouts follow
`analysis/test_score_section23.py`. Every achieved clock differs from its target.
The undershot case deliberately puts its maximum efficiency on an undershot row.
Regenerate templates with `python analysis/fixtures_section24/make_session.py` after promotion,
or the corresponding path inside this proposal before promotion.
