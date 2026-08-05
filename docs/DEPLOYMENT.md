# Deployment

## GitHub Pages

The repository contains a self-contained GitHub Pages workflow at `.github/workflows/deploy-pages.yml`. It deploys the static `dist/` output created from `site/` on every push to `main`.

Before first deployment, a repository administrator must make the one-time GitHub setting change:

1. Open **Settings → Pages** in `denzasikora-lab/ml-lineage-guardian`.
2. Select **GitHub Actions** as the build and deployment source.
3. Push the prepared `main` branch or manually run **Deploy GitHub Pages** from the Actions tab.

The workflow supplies the required Pages permissions and emits the resolved URL in the deployment environment. The expected URL is `https://denzasikora-lab.github.io/ml-lineage-guardian/`; it must not be represented as live until the workflow succeeds.

## Post-deployment smoke test

From an incognito or logged-out browser:

1. Load the public root page and confirm assets load below `/ml-lineage-guardian/`.
2. Open `/ml-lineage-guardian/health.json` and check that `status` is `ok`.
3. Click the single **Run the demo** button described in [DEMO.md](DEMO.md).
4. Open the repository’s `examples/` URL and verify JSON, SQL, patch, and write-back artifacts render without authentication.

## Production service handoff

The Pages demo is deliberately static. If a hosted API is added, configure a separate public API URL and expose `GET /api/health`, `POST /api/demo/reset`, `POST /api/demo/breaking-change`, and `POST /api/scans`. Keep all credentials in the platform secret store; do not place them in this repository or in example artifacts.
