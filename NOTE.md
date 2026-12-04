# Notes on the solution

Implementation decisions are tracked in [DECISIONS.md](DECISIONS.md).

## Main design decisions

- **Separation of concerns.** The statistics live in a pure Python module
  (`analysis.py`) with no web or database code, so they can be tested and reused on
  their own. The API, the importer and the tests all call the same functions.
- **FastAPI + PostgreSQL.** FastAPI gives typed request/response models, validation
  and Swagger docs for free. Uploads, analysis jobs and per-gene results are stored in
  PostgreSQL, so results survive restarts and application-only redeployments
  (`recreate_app_only`). The raw CSVs are stored with each dataset for reproducibility.
- **No graph database.** The networks here have a few hundred edges; edges are a
  simple table in PostgreSQL, filtered to significant genes in SQL and drawn in the
  browser with Cytoscape.js. Neo4j would add operational weight without benefit at this
  scale.
- **Asynchronous jobs, simply.** Starting an analysis returns `202` with a job ID; the
  computation runs as a FastAPI background task and the UI polls the status. This keeps
  the API contract ready for a real task queue without introducing one now.
- **Authentication.** A single user configured via environment variables, login
  returns a signed JWT (bearer token) required by every endpoint except health/login.
- **One-command start.** Docker Compose with health checks and development defaults:
  `docker compose --profile import up --build` also loads example data through the API.
  All resources carry a project label, so cleanup never touches other Docker objects.

## Statistical test and multiple-testing correction

- **Welch's t-test on log2(x+1) values.** Expression data are roughly log-normal, so
  the test is done on the log scale, where the mean difference is directly the log2
  fold change. Welch's version does not assume equal variances in the two groups,
  which is safer with 6 vs 6 samples than Student's t-test; with small n it is more
  powerful than the Mann–Whitney test, whose smallest attainable p-value with 6 vs 6
  is about 0.002 and which therefore resolves strong effects poorly after FDR correction.
- **Moderated t-test (optional).** With 3–6 samples per group, per-gene variances are
  noisy: a gene with a lucky small variance gets an extreme t. The moderated test
  (limma-style empirical Bayes) shrinks each variance towards a prior fitted to all genes,
  which stabilises p-values. It is implemented from the published moment estimators
  (`fit_f_dist`) and unit-tested against simulated data with a known prior and a hand
  computation, but not yet cross-checked against R/limma output.
- **Benjamini–Hochberg FDR.** In exploratory screens controlling the false discovery
  rate is the usual trade-off; Bonferroni (family-wise error) would be overly
  conservative for 200+ correlated tests. Genes with zero variance are reported with
  NaN and excluded from the correction.

## What I would improve or add with more time

- Cross-check the moderated test against R/limma on a shared dataset; count-based models
  (DESeq2/edgeR or pydeseq2) for raw RNA-seq counts.
- More than two groups / covariates (needs a design-matrix model and API/UI changes).
- Database migrations (Alembic, replacing the small in-place column upgrade), a real task
  queue (RQ/Celery) for large datasets, multi-user accounts, HTTPS, end-to-end
  (Playwright) tests.

Deliberately left out: user management, HTTPS/reverse proxy for production,
Kubernetes.

## Tools used, including AI assistants, and how their output was checked

> - The initial code draft was generated with Claude (Anthropic, Opus 5.5)(the only paid choice overall) based on a
>   written specification in which I specified my technology choices like docker compose, ansible, React, FastAPI and a database that I left to its choice between Neo4j and PostgreSQL; Furthermore, I specified essential CI/CD steps such as data import, deploy and clean project (without touching other containers in the host OS). 
> - After this draft was generated, I used Visual Studio Code in its automatic agent with a free account. I specified the behavior of the agent in AGENTS.md file. Then I created a repository and raised issues and respective pull requests for the problems of the initial draft. In this phase, I gradually implemented a resilent AI reviewer and made its commenting behaviour (the choices of the reviewing model and how to comment) fully configurable for both gitlab and github. 
>- I also got consultation from VS Code in Plan mode and Ask mode for implementing my ideas. 
> - Several times, I used AI Reviews (mainly gemini-4-hydrogen) as prompts for my Copilot agent on VS Code. Additionally I prompted my personal reviews to be implemented by the agent.
> - I deliberately allowed AI reviews to fail when the service is busy (503) or when there are too many requests by me (429) when the intended revew was not generated due to insufficient quota.
>- I assigned Copilot Lite as reviewer in some PRs. Due to my unpaid account, I was able to make it run only in Lite mode. It gave me an extensive review on https://github.com/giraygi/expressionlens/pull/25 where I resolved its reviews one by one by referencing the respective fixing commits. 
> - I identified problems such as inconsistencies in several components of the UI, backend, CI/CD steps and described how they should be implemented.
> - I verified the software with `make verify`, CI pipeline results, manual walkthrough of the
>   UI, checking the statistics against SciPy/statsmodels and the simulated truth,
>   reading every file.
