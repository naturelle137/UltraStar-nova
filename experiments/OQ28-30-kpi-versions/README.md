# OQ-28..OQ-30 recomputation (#478)

Disposable scripts (ADR-0022) behind [oq28-30-kpi-versions](../../docs/evidence/reports/oq28-30-kpi-versions.md). They read frozen per-song rows under `$USN_WORK_DIR/runs/` (st1-l1-dev60, st2-l1-dev, st3a-l1) and the corpus reference notes through the owner wrapper; no new measurement, nothing per-song is committed.

```
W=with-corpus
$W uv run --project tools python experiments/OQ28-30-kpi-versions/oq28.py
$W uv run --project tools python experiments/OQ28-30-kpi-versions/oq30.py
$W uv run --project tools python experiments/OQ28-30-kpi-versions/oq29_recall.py
$W uv run --project tools python experiments/OQ28-30-kpi-versions/oq29.py
```
