# Hackathon submission copy

## Pre-existing work

This project uses React and React DOM for the interactive UI, Vite for the static GitHub Pages build, Tailwind CSS and Konsta UI v5 for the iOS-style liquid-glass interface, FastAPI and Uvicorn for the local API, Docker Compose for local orchestration, and GitHub Actions for CI and Pages deployment. It was developed with assistance from OpenAI Codex; no starter template, proprietary dataset, or generated visual asset was used.

## Bugs, errors, or unexpected behavior

During verification in a restricted sandbox, Vite initially could not create an ignored temporary configuration file and returned `EPERM: operation not permitted` under `node_modules/.vite-temp`. Running the same `npm test` command with normal workspace permissions passed the complete production build, scenario tests, DataHub checks, and production checks. This was an environment-permission issue, not a user-facing runtime defect. Guardian intentionally returns HTTP 409 for non-dry-run writeback requests until a scoped service account and explicit human approval are configured.

## Generated artifacts

Yes — deterministic, synthetic, PII-free artifacts are available at [examples/](https://github.com/denzasikora-lab/ml-lineage-guardian/tree/main/examples). They include baseline lineage, breaking-change evidence, structured risk reports, remediation plans and SQL, configuration patches, plus reviewable GitHub and DataHub dry-run writeback payloads.

## DataHub contribution

Add the public `datahub-ml-incident-response` contribution PR URL here after it is opened. The final answer should state that it contributes a safe, lineage-driven workflow for investigating ML data incidents with DataHub metadata, MCP access, owner routing, dry-run remediation evidence, and explicit approval before writeback.
