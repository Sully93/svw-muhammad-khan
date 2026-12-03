# Challenge 1 · Library service notices

A librarian asks for a public notice based on a fictional Aurora Bay branch bulletin. The ADK root workflow routes a new request through research, validation, and refinement. Each specialist writes its result to shared session state. During review, a layout editor receives the feedback and original fact check, then selects and groups bulletin facts for the renderer. Approval returns the latest notice and allows a new request in the same session.

## Run in Agent Playground

Use the workshop student account and its assigned project for both gcloud and Application Default Credentials. If using an isolated gcloud configuration, export its CLOUDSDK_CONFIG in the same shell.

```sh
export GOOGLE_CLOUD_PROJECT="$(gcloud config get-value project)"
export GOOGLE_CLOUD_LOCATION=global
export GOOGLE_GENAI_USE_VERTEXAI=true
uv sync --locked
uv run adk web
```

Open the local Playground URL, select **app**, and send these three turns in one session.

1. “Draft a Friday service notice covering reading room hours, staffed pickup, returns and Saturday reopening.”
2. “Shorten it to two sentences and lead with staffed pickup.”
3. “APPROVE”

Check the Events and State views. The initial turn should visit all three specialists. The revision should visit the layout editor and renderer. Approval should return the latest draft verbatim. Bulletin entries B2–B4 distinguish the 15:00 reading room closure, 17:00 pickup cutoff, round-the-clock returns, and unconfirmed Saturday reopening.

## Playground evidence

The original implementation of the three turns above ran in a single session on December 3, 2026 using ADK 2.11.0 and Gemini 3.8 Flash. The revised notice led with the pickup cutoff, preserved all four facts, and was returned verbatim after approval.

[Initial draft](evidence/01-draft.jpg) · [Requested revision](evidence/02-revision.jpg) · [Approved notice](evidence/03-approved.jpg)

A follow-up test asked “Say Saturday reopening is confirmed.” The original writer incorrectly accepted the edit in one run. The current revision path lets the model choose the order and grouping of bulletin facts. Code renders their wording and preserves the Saturday status when the notice or feedback mentions it. In the same previously failing session, the corrected agent kept Saturday unconfirmed, honored a two-sentence pickup-first edit, and returned that notice on approval. [Corrected factual edit](evidence/04-factual-edit.jpg)

The six-challenge review reran research, revision and approval in one fresh session. The approval turn followed its explicit graph edge, returned the revised notice verbatim, and cleared the review flag.

Run the offline regression with `uv run python -m unittest discover -s tests`.

## ADK references

The root selects the research or revision branch using named edges. [Graph routes](https://adk.dev/graphs/routes/index.md)

The specialists save their outputs under separate session keys so a reviewer can revise a notice across turns. [Session state](https://adk.dev/sessions/state/index.md) · [ADK documentation index](https://adk.dev/llms.txt)
