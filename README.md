# ExpressionLens – differential expression web app

A small web application that makes a two-group differential expression analysis
available to users without coding skills:

1. **Analysis module** (`backend/app/analysis.py`): per-gene log2 fold change,
   Welch's t-test (default) or a limma-style moderated t-test, with Benjamini–Hochberg
   FDR correction.
2. **REST API** (FastAPI): upload input files, start an analysis, poll its status,
   fetch results (JSON or CSV) and a network of significant genes. JWT-protected.
3. **Browser UI** (React): upload, run, sortable/filterable results table and an
   interactive gene–gene network (Cytoscape.js) coloured by fold change.
4. **Engineering**: unit + API tests, Docker Compose (one command), GitLab CI and
   GitHub Actions, Ansible roles for deploy / import / clean.

Design rationale and limitations are summarised in [NOTE.md](NOTE.md);
implementation decisions are tracked in [DECISIONS.md](DECISIONS.md).

---

## Quick start

Requirements: **Docker** with the Compose plugin (Docker Desktop on macOS/Windows).
Nothing else needs to be installed on the host.

```bash
git clone <this repository> && cd expressionlens-de
docker compose --profile import up --build
```

Open <http://localhost:8080> and sign in with **admin / admin** (development defaults).
The `import` profile loads an example dataset (200 genes, 6 vs 6 samples) and an edge
list, and runs a first analysis, so results are visible right away.

Without example data: `docker compose up --build`, then upload the files from
`data/sample/` in the UI. To try the STRING mapping, upload `string_links.txt` as the edge
list and `string_protein_info.txt` as the *ID mapping* file (after running an analysis on
`expression.csv` and `annotation.csv`); the UI should report 3 skipped edges.

| URL | |
| --- | --- |
| <http://localhost:8080> | Web UI (nginx, proxies `/api`) |
| <http://localhost:8080/api/docs> | Interactive API documentation (Swagger) |
| <http://localhost:8001/api/health> | Backend directly |

Stop with `docker compose down` (data is kept in the `pgdata` volume) or
`make clean-all` to remove everything including data.

### Configuration

All settings have development defaults. For anything beyond local use, copy
`.env.example` to `.env` and set at least `APP_PASSWORD`, `JWT_SECRET` and
`POSTGRES_PASSWORD`.

---

## Using the application

**Analysis tab** – upload an expression table and a sample annotation, pick the
reference group, start the analysis. The table can be sorted by any column, filtered
by gene name and adjusted p-value, and downloaded as CSV.

**Network tab** – select a finished analysis, then upload or select a gene–gene
interaction list for that analysis. Lists from older imports remain available to all
analyses. Choose thresholds (adjusted p, |log2 FC|) and display significant genes.
Node colour: blue = lower, red = higher in the comparison group; click a node for its values.

### Input formats

Comma-, tab- or semicolon-separated text with a header row.

`expression.csv` – genes as rows, samples as columns (linear scale by default; untick
"Apply log2(x+1)" for data that is already log-transformed):

```
gene,ctrl_1,ctrl_2,ctrl_3,ctrl_4,ctrl_5,ctrl_6,treat_1,...
GENE001,816.47,612.05,681.95,652.62,750.03,1009.38,700.32,...
```

`annotation.csv` – exactly two groups, at least two samples each:

```
sample,group
ctrl_1,control
treat_1,treated
```

`edges.csv` – `gene_a,gene_b[,score]`. STRING exports (`#node1 node2 ... combined_score`)
are accepted as well, including the space-separated `protein.links` downloads; scores on a
0–1000 scale are rescaled to 0–1.

**STRING protein IDs → gene symbols.** Downloaded STRING files use protein IDs
(`9606.ENSP…`). Upload the matching `<taxon>.protein.info.txt` (or any two-column
`id,symbol` table) as the optional *ID mapping* file next to the edge list; the taxon
prefix is ignored, edges with an unmapped ID are skipped and the number is reported.
Exports from the STRING website that already contain gene names need no mapping.

**Statistical test.** *Welch* is the default. *Moderated* shrinks each gene's variance
towards a prior estimated from all genes (empirical Bayes, as in limma's `eBayes`), which
stabilises p-values for small groups. It assumes roughly equal variances within a gene
and normally distributed log values; it is not a count model (see NOTE.md).

The sample files were generated with `python -m app.simulate ../data/sample` (run in
`backend/`, fixed seed).

### Try the STRING ID mapping with the sample files

`data/sample/` contains the same interactions in the format of a STRING download:

| File | Content |
| --- | --- |
| `string_links.txt` | Edge list like STRING's `protein.links`: space-separated, both directions, scores 0–1000, protein IDs such as `9606.ENSPSIM000001` |
| `string_protein_info.txt` | Mapping like STRING's `protein.info`: tab-separated, columns `#string_protein_id`, `preferred_name`, … |

The protein IDs are **simulated** (`ENSPSIM…`), not real STRING data. Real STRING files use the
same layout. Download `<taxon>.protein.links.<version>.txt.gz` and `<taxon>.protein.info.<version>.txt.gz`
for your organism, unzip them and use them the same way.

Without the mapping file the edges would contain protein IDs, which do not match the gene names
in your expression table, so they could not be shown in the network. The mapping translates the
IDs to gene symbols while uploading.

**In the UI**

1. On the **Analysis** tab, upload `expression.csv` and `annotation.csv` and run an analysis.
2. Open the **Network** tab. Under *Analyses and interaction lists*, make sure the finished
   analysis is selected ("Use this analysis").
3. Under *Upload to selected analysis*, choose `string_links.txt` as the edge list and
   `string_protein_info.txt` as *ID mapping (optional)*, then click **Upload**.
4. The page reports "3 edge(s) skipped: identifier not found in the mapping file". That is
   expected: three extra edges in the sample point to proteins that are not in the info file.
5. Select the new list and click **Show network**.

**With curl** (after the steps in the API example below, so `$AUTH`, `$API` and `$JOB` are set)

```bash
curl -s -H "$AUTH" -F analysis_id=$JOB \
  -F file=@data/sample/string_links.txt \
  -F id_map=@data/sample/string_protein_info.txt $API/edges
# the response contains "n_edges": 314 and "n_unmapped": 3
```

Rules: the taxon prefix (`9606.`) is ignored; the mapping may also be any two-column table
`id,symbol`; edges with an ID missing from the mapping are skipped and counted in `n_unmapped`;
A–B and B–A are stored as one edge. If no ID can be mapped, the upload fails with a 422 error.

### API example (curl)

```bash
API=http://localhost:8080/api
TOKEN=$(curl -s -X POST $API/auth/login -d "username=admin&password=admin" | python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")
AUTH="Authorization: Bearer $TOKEN"

# upload
DATASET=$(curl -s -H "$AUTH" -F expression=@data/sample/expression.csv \
  -F annotation=@data/sample/annotation.csv $API/datasets | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")

# start the analysis (runs in the background) and check its status
JOB=$(curl -s -H "$AUTH" -H "Content-Type: application/json" \
  -d "{\"dataset_id\": \"$DATASET\", \"reference_group\": \"control\"}" $API/analyses \
  | python3 -c "import sys,json;print(json.load(sys.stdin)['id'])")
curl -s -H "$AUTH" $API/analyses/$JOB

# results as JSON or CSV
curl -s -H "$AUTH" "$API/analyses/$JOB/results?format=csv" | head
```

| Method | Endpoint | Description |
| --- | --- | --- |
| POST | `/api/auth/login` | form `username`, `password` → bearer token |
| POST | `/api/datasets` | multipart `expression`, `annotation`, optional `name` |
| GET | `/api/datasets` | list datasets |
| POST | `/api/edges` | multipart `file`, optional `name` and `analysis_id` |
| GET | `/api/edges` | list edge lists; optional `analysis_id` filters to that analysis and legacy shared lists |
| POST | `/api/analyses` | `{dataset_id, reference_group?, log_transform?}` → 202 |
| GET | `/api/analyses/{id}` | status: queued / running / done / failed |
| GET | `/api/analyses/{id}/results` | `?format=json\|csv` |
| GET | `/api/analyses/{id}/network` | `?edge_list_id=…&padj=0.05&min_abs_lfc=1` |
| GET | `/api/health` | liveness (no auth) |

---

## Tests

```bash
make test          # backend: ruff + pytest in Docker; frontend: type-check + build + Vitest
make verify        # tests, start the stack, smoke-test UI and API
```

- `backend/tests/test_analysis.py` – statistics on simulated data with known truth
  (planted genes are found, few false positives), Welch t-test against SciPy, BH
  against hand-computed values and `statsmodels`, the moderated t-test (prior
  recovery from simulated variances, hand computation, shrinkage), STRING ID mapping,
  input validation.
- `backend/tests/test_api.py` – authentication, the full upload → analyse → results →
  network flow, error responses.

Locally the API tests use in-memory SQLite; CI runs them against PostgreSQL
(`TEST_DATABASE_URL`).

Without Docker: `cd backend && pip install -r requirements-dev.txt && pytest`.

### Continuous integration

- **GitLab** (`.gitlab-ci.yml`): lint (ruff, Ansible syntax, ansible-lint) → test
  (pytest with a PostgreSQL service, frontend build) → build (Docker images) →
  deploy (manual, Ansible).
- **GitHub Actions** (`.github/workflows/ci.yml`): the same tests plus an end-to-end
  job that starts the compose stack with the importer and smoke-tests it.

The AI review jobs require `REVIEWER_API_KEY` and, on GitLab, `GITLAB_API_TOKEN` as
CI/CD secrets. `REVIEWER_URL` can be set as a GitHub Actions repository variable or
a GitLab project/group CI/CD variable; when unset, the reviewer script uses its
default Gemini endpoint. By default, `gemini-3.8-flash` is used as the fallback
after primary retries are exhausted for retryable HTTP 5xx errors, or immediately
when the primary returns HTTP 429. A 429 with a Gemini retry hint of 60 seconds or
less is retried once before failing over. Set `REVIEWER_FALLBACK_URL` in the same
variable scope to override the endpoint, or set it to `off` to disable fallback.
The fallback uses the same API key and retry policy; other errors, including
authentication and invalid-model errors, do not trigger it. GitHub reviews run when
a same-repository pull request
opens and on associated source-branch pushes; the workflow retrieves the diff
locally with Git. GitHub's push and same-repository PR workflows and GitLab's
same-project merge-request job execute `scripts/ai_review.py` from the PR/MR
branch with `REVIEWER_API_KEY` and the platform API token. Use them only for
trusted contributors until they are hardened.
GitLab posts each review as a new merge request note by default. Set
`REVIEW_COMMENT_MODE` to `new` (the default), `update`, or `off` using a GitHub
Actions repository variable or GitLab project/group CI/CD variable. `new` adds a
fresh comment or note on every run. `update` edits an existing marked review
authored by the GitHub Actions bot or GitLab token owner, creating one if none
exists. `off` skips review generation and comment publishing.

Dependabot checks GitHub Actions, backend Python requirements, frontend npm
packages and Docker manifests weekly, with its configuration in
`.github/dependabot.yml`. It does not update image pins in `.gitlab-ci.yml`;
review those separately.

---

## Deployment with Docker Compose

Docker Compose runs PostgreSQL, the API and the web UI on a single Docker host.
From the repository root, copy the example configuration and replace its
development credentials:

```bash
cp .env.example .env
```

Set strong, unique values for `APP_PASSWORD`, `POSTGRES_PASSWORD` and `JWT_SECRET`.
The `.env` file is ignored by Git. Change `FRONTEND_PORT` or `BACKEND_PORT` if
their defaults (`8080` and `8001`) are already in use. Give each separate
installation a unique `COMPOSE_PROJECT_NAME` to keep its containers and database
volume separate.
Set `VITE_SOURCE_URL` to the corresponding public source revision or release tag
if it differs from this repository's default source link. This is embedded into
the frontend at build time, so rebuild the frontend after changing it.

Start the application:

```bash
docker compose up --build -d
docker compose ps
curl -fsS http://localhost:8080/api/health
```

The web UI is available at `http://<host>:<FRONTEND_PORT>` (default port `8080`).
If you change `FRONTEND_PORT`, use that port in the health-check URL as well.
To load the example dataset and run its initial analysis, start the optional
importer profile instead:

```bash
docker compose --profile import up --build -d
```

To deploy an update, pull the new source and run `docker compose up --build -d`
again. The PostgreSQL data is stored in the `pgdata` named volume and survives
container recreation. Stop the application while keeping its data with
`docker compose down`. **To permanently delete the database volume as well**, run
`docker compose down -v`.

To rebuild and recreate only the backend and frontend without starting or
recreating the database, run:

```bash
docker compose up -d --build --force-recreate --no-deps backend frontend
```

The Compose file publishes HTTP ports directly and does not configure TLS. For a
public deployment, place it behind a TLS-terminating reverse proxy and restrict
access to the backend port.

---

## Deployment with Ansible

Ansible (≥ 2.15) and the `community.docker` collection are needed on the control node.
Every setting lives in `ansible/group_vars/all.yml`.

```bash
cd ansible
ansible-galaxy collection install -r requirements.yml

ansible-playbook site.yml                            # deploy (db, backend, frontend)
ansible-playbook site.yml -e recreate_app_only=true  # rebuild backend + frontend, keep the database
ansible-playbook site.yml --tags import              # load example data via the importer
ansible-playbook site.yml --tags clean               # remove this project's Docker artifacts
```

| Role | What it does |
| --- | --- |
| `deploy` | optionally installs Docker, fetches the code (`source_mode`: inplace / git / local), writes `.env`, runs `docker compose up --build`, waits for `/api/health` |
| `import` | runs the importer container (when `run_import: true` or `--tags import`) |
| `clean_project` | removes only containers, networks and built images labelled `com.expressionlens.project=<project_name>`; volumes only with `clean_remove_volumes: true`; tagged `never`, so it runs only with `--tags clean` |

**`recreate_app_only: true`** rebuilds and force-recreates only `backend` and
`frontend` (`--no-deps`). The database container and the `pgdata` volume are not
touched, so uploaded data and results survive an application update.

By default the inventory targets `localhost` and deploys the checked-out repository in
place. For a server: add it to `inventory.ini`, set `source_mode: git`, `git_repo`,
and vault the passwords (`ansible-vault encrypt_string`).

---

## Project structure

```
backend/          FastAPI app, analysis module, importer, tests, Dockerfile
  app/analysis.py   statistics (no web dependencies)
  app/simulate.py   simulated expression data + edge list
  app/importer.py   data import service (loads data through the API)
frontend/         React + Vite + TypeScript, nginx config, Dockerfile
data/sample/      example input files
ansible/          playbook, group_vars/all.yml, roles deploy/import/clean_project
scripts/          GitHub/GitLab AI review generation and comment publishing
docker-compose.yml, Makefile, .gitlab-ci.yml, .github/workflows/ci.yml
```
