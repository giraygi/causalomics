# Changelog

Notable changes to this project are documented here.

## [1.0.0] - 2026-11-30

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
