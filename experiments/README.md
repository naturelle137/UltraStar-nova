# experiments/

Disposable spike code per experiment: `experiments/DR-EXnn-<slug>/` (ADR-0022). Never imported by product or tools; kept shortcuts become TD rows (GOV-TD1).

Each experiment directory has a `README.md` with the ADR-0013 / DR-DX10 fields; without all of them the experiment is not ready:

| Field | Content |
|---|---|
| served capability | TL-P ID + BZ criterion |
| hypothesis | falsifiable statement |
| metric | SP-K product metric (method metrics are diagnostics only) |
| decision rule | threshold, or the procedure that sets it |
| timebox | duration; at most one extension (cto) |
| stop | ADR-0013 stop criteria that apply |
| fallback | next strand alternative, then fallback; record negative results |

Data: only via `USN_*` variables (`usn.paths`); outputs under `USN_WORK_DIR/runs/<run-id>/` (`usn-work new-run`).
