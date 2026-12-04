#!/usr/bin/env python3
"""Generate a Gemini code review and publish it to GitHub or GitLab."""

from __future__ import annotations

import http.client
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

COMMENT_MARKER = "<!-- expressionlens-ai-review -->"
COMMENT_HEADER = f"{COMMENT_MARKER}\n### 🤖 Automated AI Code Review\n\n"
COMMENT_LIMIT_BYTES = 60_000
TRUNCATION_NOTICE = "\n\n[Review truncated to fit the comment size limit.]"
MAX_DIFF_CHARS = 500_000
MAX_ATTEMPTS = 5
MAX_RATE_LIMIT_RETRY_SECONDS = 60
RETRYABLE_STATUSES = {500, 502, 503, 504}
FALLBACK_STATUSES = {429, 500, 502, 503, 504}
DEFAULT_REVIEWER_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "gemini-4-hydrogen:generateContent"
)
DEFAULT_REVIEWER_FALLBACK_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "gemini-3.8-flash:generateContent"
)


def required_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} must be configured for AI review.")
    return value


def _retry_delay_seconds(error_body: str) -> float | None:
    try:
        payload = json.loads(error_body)
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict) or not isinstance(payload.get("error"), dict):
        return None
    details = payload["error"].get("details")
    if not isinstance(details, list):
        return None
    for detail in details:
        if (
            isinstance(detail, dict)
            and detail.get("@type") == "type.googleapis.com/google.rpc.RetryInfo"
        ):
            retry_delay = detail.get("retryDelay")
            if isinstance(retry_delay, str) and retry_delay.endswith("s"):
                try:
                    return float(retry_delay[:-1])
                except ValueError:
                    return None
    return None


def _request_gemini(url: str, payload: bytes, api_key: str) -> object:
    for attempt in range(MAX_ATTEMPTS):
        request = urllib.request.Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        )
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            error_body = error.read().decode("utf-8", errors="replace")
            error.close()
            if error.code == 429:
                retry_delay = _retry_delay_seconds(error_body)
                if (
                    attempt == 0
                    and retry_delay is not None
                    and 0 <= retry_delay <= MAX_RATE_LIMIT_RETRY_SECONDS
                ):
                    print(
                        f"Gemini rate limit HTTP 429; retrying in {retry_delay:g}s "
                        f"(attempt 2/{MAX_ATTEMPTS})."
                    )
                    time.sleep(retry_delay)
                    continue
                print("Gemini API error:", error_body)
                raise error
            if error.code not in RETRYABLE_STATUSES or attempt == MAX_ATTEMPTS - 1:
                print("Gemini API error:", error_body)
                raise
            retry_reason = f"HTTP {error.code}"
        except (urllib.error.URLError, TimeoutError, http.client.HTTPException) as error:
            if attempt == MAX_ATTEMPTS - 1:
                print("Gemini network error:", error)
                raise
            retry_reason = f"network error: {error}"

        delay = min(2 ** (attempt + 1), 30)
        print(
            f"Gemini request failed with {retry_reason}; retrying in {delay}s "
            f"(attempt {attempt + 2}/{MAX_ATTEMPTS})."
        )
        time.sleep(delay)

    raise RuntimeError("Gemini request exhausted retries without a response.")


def generate_review() -> str | None:
    api_key = required_env("REVIEWER_API_KEY")
    url = os.environ.get("REVIEWER_URL", "").strip() or DEFAULT_REVIEWER_URL
    fallback_override = os.environ.get("REVIEWER_FALLBACK_URL", "").strip()
    fallback_url = (
        ""
        if fallback_override.lower() == "off"
        else fallback_override or DEFAULT_REVIEWER_FALLBACK_URL
    )

    diff_path = os.environ.get("PR_DIFF_FILE", "pr_diff.txt")
    with open(diff_path, encoding="utf-8", errors="replace") as diff_file:
        diff = diff_file.read()
    if not diff.strip():
        return None

    diff_truncated = len(diff) > MAX_DIFF_CHARS
    if diff_truncated:
        diff = diff[:MAX_DIFF_CHARS]

    prompt = (
        "You are a senior software engineer reviewing a code change. "
        "Provide a concise, constructive code review highlighting potential bugs, "
        "edge cases, security issues, and clean-code improvements. "
        "If there are no actionable issues or worthwhile improvements, respond "
        'exactly: "No blocking findings; this appears merge-ready." Otherwise, '
        "report only the findings and do not claim that the change is merge-ready. "
        "Do not add a preamble or conclusion. "
        + (
            "The diff was truncated due to its size; clearly state that this review "
            "covers only part of the changes. "
            if diff_truncated
            else ""
        )
        + "\n\n"
        + diff
    )
    payload = json.dumps(
        {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0}}
    ).encode("utf-8")

    try:
        result = _request_gemini(url, payload, api_key)
    except urllib.error.HTTPError as primary_error:
        if not fallback_url or primary_error.code not in FALLBACK_STATUSES:
            raise

        failure_context = (
            "after a rate-limit response"
            if primary_error.code == 429
            else "after retries"
        )
        print(
            f"Primary Gemini endpoint returned HTTP {primary_error.code} {failure_context}; "
            "trying REVIEWER_FALLBACK_URL."
        )
        try:
            result = _request_gemini(fallback_url, payload, api_key)
        except (
            urllib.error.URLError,
            TimeoutError,
            http.client.HTTPException,
        ) as fallback_error:
            raise RuntimeError(
                f"Primary Gemini endpoint failed with HTTP {primary_error.code}; "
                f"fallback endpoint also failed: {fallback_error}"
            ) from fallback_error

    if not isinstance(result, dict):
        raise RuntimeError("Gemini returned an unexpected response payload.")
    candidates = result.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        feedback = result.get("promptFeedback", {})
        reason = (
            feedback.get("blockReason", "unspecified")
            if isinstance(feedback, dict)
            else "unspecified"
        )
        raise RuntimeError(f"Gemini returned no review candidate (block reason: {reason}).")
    candidate = candidates[0]
    if not isinstance(candidate, dict):
        raise RuntimeError("Gemini returned a malformed review candidate.")
    content = candidate.get("content", {})
    parts = content.get("parts", []) if isinstance(content, dict) else []
    if not isinstance(parts, list):
        raise RuntimeError("Gemini returned malformed review parts.")
    review = "".join(
        part["text"]
        for part in parts
        if (
            isinstance(part, dict)
            and isinstance(part.get("text"), str)
            and not part.get("thought")
        )
    ).strip()
    if not review:
        raise RuntimeError("Gemini returned a candidate without review text.")
    return review


def comment_body(review: str) -> str:
    body = COMMENT_HEADER + review
    if len(body.encode("utf-8")) <= COMMENT_LIMIT_BYTES:
        return body

    available_bytes = (
        COMMENT_LIMIT_BYTES
        - len(COMMENT_HEADER.encode("utf-8"))
        - len(TRUNCATION_NOTICE.encode("utf-8"))
    )
    shortened = review.encode("utf-8")[:available_bytes].decode("utf-8", errors="ignore")
    return COMMENT_HEADER + shortened + TRUNCATION_NOTICE


def request_json(
    url: str,
    headers: dict[str, str],
    *,
    payload: dict | None = None,
    method: str | None = None,
    timeout: int = 30,
) -> object:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            content = response.read()
    except urllib.error.HTTPError as error:
        print(
            "Review comment API error:",
            error.code,
            error.read().decode("utf-8", errors="replace"),
        )
        raise
    return json.loads(content.decode("utf-8")) if content else None


def github_comments_url() -> str:
    repository = required_env("REPO")
    pull_request = required_env("PR_NUMBER")
    return f"https://api.github.com/repos/{repository}/issues/{pull_request}/comments"


def review_comment_mode() -> str:
    mode = os.environ.get("REVIEW_COMMENT_MODE", "new").strip().lower() or "new"
    if mode not in {"new", "update", "off"}:
        raise RuntimeError(
            "REVIEW_COMMENT_MODE must be 'new', 'update', or 'off'."
        )
    return mode


def publish_github_comment(body: str) -> None:
    comment_mode = review_comment_mode()
    if comment_mode == "off":
        return

    comments_url = github_comments_url()
    headers = {
        "Authorization": f"Bearer {required_env('GH_TOKEN')}",
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
    }

    comment_id = None
    if comment_mode == "update":
        page = 1
        while True:
            list_url = f"{comments_url}?per_page=100&page={page}"
            comments = request_json(list_url, headers)
            if not isinstance(comments, list):
                raise RuntimeError("GitHub returned an unexpected comments payload.")
            existing = next(
                (
                    comment
                    for comment in comments
                    if isinstance(comment, dict)
                    and isinstance(comment.get("body"), str)
                    and comment["body"].startswith(COMMENT_MARKER)
                    and isinstance(comment.get("user"), dict)
                    and comment["user"].get("login") == "github-actions[bot]"
                ),
                None,
            )
            if existing is not None:
                comment_id = existing.get("id")
                if not isinstance(comment_id, int):
                    raise RuntimeError("GitHub returned a malformed AI review comment.")
                break
            if len(comments) < 100:
                break
            page += 1

    comment_url = (
        f"https://api.github.com/repos/{required_env('REPO')}/issues/comments/{comment_id}"
        if comment_id is not None
        else comments_url
    )
    request_json(
        comment_url,
        headers,
        payload={"body": body},
        method="PATCH" if comment_id is not None else "POST",
    )


def publish_gitlab_note(body: str) -> None:
    comment_mode = review_comment_mode()
    if comment_mode == "off":
        return

    api_url = required_env("CI_API_V4_URL").rstrip("/")
    project_id = urllib.parse.quote(required_env("CI_PROJECT_ID"), safe="")
    merge_request_iid = urllib.parse.quote(required_env("CI_MERGE_REQUEST_IID"), safe="")
    notes_url = (
        f"{api_url}/projects/{project_id}/merge_requests/{merge_request_iid}/notes"
    )
    headers = {
        "PRIVATE-TOKEN": required_env("GITLAB_API_TOKEN"),
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

    note_url = notes_url
    method = "POST"
    if comment_mode == "update":
        current_user = request_json(f"{api_url}/user", headers)
        if (
            not isinstance(current_user, dict)
            or not isinstance(current_user.get("id"), int)
        ):
            raise RuntimeError("GitLab returned a malformed current-user payload.")
        bot_user_id = current_user["id"]

        page = 1
        while True:
            query = urllib.parse.urlencode({"per_page": 100, "page": page})
            notes = request_json(f"{notes_url}?{query}", headers)
            if not isinstance(notes, list):
                raise RuntimeError(
                    "GitLab returned an unexpected merge request notes payload."
                )
            existing = next(
                (
                    note
                    for note in notes
                    if isinstance(note, dict)
                    and not note.get("system")
                    and isinstance(note.get("body"), str)
                    and note["body"].startswith(COMMENT_MARKER)
                    and isinstance(note.get("author"), dict)
                    and note["author"].get("id") == bot_user_id
                ),
                None,
            )
            if existing is not None:
                note_id = existing.get("id")
                if not isinstance(note_id, int):
                    raise RuntimeError("GitLab returned a malformed AI review note.")
                note_url = f"{notes_url}/{note_id}"
                method = "PUT"
                break
            if len(notes) < 100:
                break
            page += 1

    request_json(
        note_url,
        headers,
        payload={"body": body},
        method=method,
    )


def main() -> None:
    if review_comment_mode() == "off":
        print("AI review disabled by REVIEW_COMMENT_MODE=off.")
        return

    platform = required_env("REVIEW_PLATFORM").lower()
    if platform not in {"github", "gitlab"}:
        raise RuntimeError("REVIEW_PLATFORM must be either 'github' or 'gitlab'.")

    review = generate_review()
    if review is None:
        return

    body = comment_body(review)
    if platform == "github":
        publish_github_comment(body)
    else:
        publish_gitlab_note(body)


if __name__ == "__main__":
    main()
