# Decisions

- Decision — Retry transient Gemini API and network errors with bounded exponential backoff so temporary service spikes do not immediately fail reviews.
- Decision — Configure the Gemini model through a repository variable with a verified default so model changes do not require editing the embedded script.
- Decision — Update the existing marked AI review comment on PR pushes to avoid duplicate bot comments.
- Decision — Scope newly uploaded interaction lists to the selected analysis while retaining unscoped lists as shared legacy data for compatibility.
- Decision — Reject edge uploads only for failed analyses; keep queued/running uploads supported for the importer workflow.
- Decision — Limit automatic dataset-load retries to five retries so persistent failures can be retried explicitly in the UI.
- Decision — Require the AI reviewer to emit the merge-ready sentence only when there are no actionable issues or worthwhile improvements.
- Decision — Fail AI review visibly when its API secret is missing instead of reporting an apparently successful no-op workflow.
- Decision — Keep the interface refresh CSS-first and dependency-free so responsive styling can improve without changing established workflows.
- Decision — Keep Cytoscape’s built-in CoSE layout and add accessible controls and graph data lists instead of introducing a visualization plugin.
- Decision — Scope network analysis navigation to the selected dataset and load interaction lists as analyses are expanded to keep browsing focused and responsive.
