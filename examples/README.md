# Example artifacts

Every file in this directory is a deterministic fixture for the same synthetic `account_age_days` null-rate regression. IDs, timestamps, owners, and names are intentionally fictional; no secrets or PII are included.

| Directory | Read first | Purpose |
| --- | --- | --- |
| `baseline/` | `pipeline-catalog.json` | Known-safe source quality contract and consumer inventory |
| `breaking-change/` | `schema-diff.json` | Nullability-contract breach and resolved blast radius |
| `reports/` | `risk-report.json` | Machine-readable impact record for Q-01 |
| `generated-fixes/` | `remediation-plan.md` | Human and machine implementation materials |
| `writeback/` | `github-issue-payload.json` | Integration-ready serialized outputs |
| `screenshots/` | `README.md` | Local visual capture provenance |

To reproduce the on-page result, run `npm run dev`, simulate the quality regression, then run the full scan. The visible report corresponds to `reports/risk-report.json`.
