# Decisions

- Decision — Retry transient Gemini API and network errors with bounded exponential backoff so temporary service spikes do not immediately fail reviews.
- Decision — Configure the Gemini model through a repository variable with a verified default so model changes do not require editing the embedded script.
- Decision — Update the existing marked AI review comment on PR pushes to avoid duplicate bot comments.
- Decision — Scope newly uploaded interaction lists to the selected analysis while retaining unscoped lists as shared legacy data for compatibility.
- Decision — Reject edge uploads only for failed analyses; keep queued/running uploads supported for the importer workflow.
- Decision — Limit automatic dataset-load retries to five retries so persistent failures can be retried explicitly in the UI.
- Decision — Require the AI reviewer to emit the merge-ready sentence only when there are no actionable issues or worthwhile improvements.
- Decision — Fail AI review visibly when its API secret is missing instead of reporting an apparently successful no-op workflow.
- Decision — Share AI review logic across GitHub and GitLab, and limit GitLab note publishing to same-project merge requests so fork pipelines do not receive review credentials.
- Decision — Post new GitLab AI review notes by default, with an explicit update mode for workflows that prefer one mutable bot comment.
- Decision — Trigger GitHub reviews on PR open and source-branch pushes for pre-merge feedback; run branch-code review workflows only for trusted same-repository contributors until hardened.
- Decision — Keep the interface refresh CSS-first and dependency-free so responsive styling can improve without changing established workflows.
- Decision — Keep Cytoscape’s built-in CoSE layout and add accessible controls and graph data lists instead of introducing a visualization plugin.
- Decision — Scope network analysis navigation to the selected dataset and load interaction lists as analyses are expanded to keep browsing focused and responsive.
- Decision — License the project under GNU AGPL version 3 so network users receive the corresponding source-code rights.
- Decision — Record the first release as 1.0.0 in the changelog, matching the backend and frontend package metadata.
- Decision — Show a version-specific source-code link on both login and application screens to make AGPL network source access visible.
- Decision — Centralize the AGPL source link and allow deployments to set its build-time URL so it can point to the source corresponding to the running version.
