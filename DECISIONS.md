# Decisions

- Decision — Retry transient Gemini API errors with bounded exponential backoff so temporary service spikes do not immediately fail reviews.
- Scope newly uploaded interaction lists to the selected analysis; retain existing unscoped lists as shared legacy data for compatibility.
