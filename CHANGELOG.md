# Changelog

Notable changes to this project are documented here.

## [1.0.1] - 2026-12-02

### Added

- Optional limma-style moderated t-test (`method: "moderated"`), selectable in the UI and API.
- Volcano plot of the results with adjustable adjusted-p and fold-change thresholds.
- Optional ID mapping file for edge-list uploads (STRING `protein.info` or two-column
  tables); space-separated STRING `protein.links` files are now parsed.
- Frontend unit tests (Vitest, Testing Library), run by `make test-frontend` and CI.

### Changed

- `analyses` gained a `method` column; existing databases are upgraded in place on startup.
- The Network tab now lets you switch datasets and refreshes the analysis list. Its
  responsive layout places browsing, upload, and filter controls side by side on
  larger screens, bringing the network into view sooner.
- AI PR reviews now support a configurable Gemini fallback and quota-aware retries.

### Fixed

- Moderated analyses now fall back to an equal-variance t-test when fewer than
  three genes have usable variance instead of failing.
- STRING score scaling is now determined before rows with unmapped identifiers are discarded.
- Selecting an analysis from the Network tab now synchronizes run controls to its
  dataset without replacing the selected analysis.
- Unmapped edge counts are persisted and returned by subsequent edge-list
  requests; existing records default to zero.

## [1.0.0] - 2026-12-01

### Added

- Differential expression analysis for two groups using Welch's t-test and
  Benjamini–Hochberg false-discovery-rate correction.
- A web interface to upload expression and sample-annotation files, run analyses,
  inspect sortable and filterable results, and download results as CSV.
- Interactive gene-network exploration with analysis-specific interaction lists,
  significance thresholds, and support for STRING edge exports.
- A FastAPI backend with JWT authentication and asynchronous analysis jobs.
- Docker Compose quick start with optional sample-data import, plus Ansible workflows
  for deployment, import, and project cleanup.
- Backend and frontend tests and CI pipelines for GitHub Actions and GitLab CI.

### Known limitations

- Authentication uses a single configured account; multi-user accounts are not
  included.
- Docker Compose does not provide TLS. Public deployments need a TLS-terminating
  reverse proxy and strong, unique credentials.
