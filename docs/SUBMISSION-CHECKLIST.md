# Submission readiness checklist

## Repository completeness

- [x] Source code, static assets, deterministic fixtures, build scripts, and test are committed.
- [x] Setup, demo, deployment, and architecture documentation are present.
- [x] Root [`LICENSE`](../LICENSE) contains the unmodified Apache License 2.0 text.
- [ ] Confirm in the GitHub repository **About** area that GitHub detects and shows `Apache-2.0` after the license is pushed.
- [ ] Confirm repository visibility remains **Public** from a logged-out browser.

## Public test URL

- [x] GitHub Pages workflow builds `site/` into `dist/` and deploys on `main`.
- [x] Relative asset paths support the `/ml-lineage-guardian/` base path.
- [x] Static health document, demo reset, breaking-change simulation, full scan, and findings view are implemented.
- [ ] After the initial push, verify `https://denzasikora-lab.github.io/ml-lineage-guardian/` is publicly reachable and functional.

## Generated artifacts

- [x] `examples/baseline/` contains source contracts and lineage paths.
- [x] `examples/breaking-change/` contains schema diff and impact graph.
- [x] `examples/reports/` contains a structured risk report.
- [x] `examples/generated-fixes/` contains remediation plan, migration SQL, and configuration patch.
- [x] `examples/writeback/` contains GitHub and DataHub payloads.
- [ ] Add a supplied, reviewed screenshot to `examples/screenshots/` before final submission (visual asset generation is intentionally deferred).
- [x] README links directly to `https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples` and explains sample outputs.
