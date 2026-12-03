# Challenge 1 · Library service notices

A librarian turns a fictional branch bulletin into a public notice, edits it over several turns, and approves the final wording. The [ADK workflow](app/agent.py) keeps the bulletin small enough that a reviewer can check every claim. It distinguishes Friday's reading-room closure from the later pickup cutoff and leaves Saturday reopening unconfirmed.

## How the workflow works

| Operator action | Graph path | State handed to the next step |
| --- | --- | --- |
| Request a new notice | Research → validate → refine | The research agent selects bulletin facts, the validator checks them against the original, and the writer receives both findings and validation. The notice is saved for review. |
| Request an edit | Layout editor → renderer | The editor arranges approved fact IDs into sentences. The renderer supplies their wording from the bulletin, saves the revised notice, and asks for approval. |
| Reply `APPROVE` | Approval branch | Returns the saved notice under an approval label and clears the review flag. A new request can begin in the same session. |

Research precedes validation because the validator needs the findings. Refinement then uses the fact check. Keeping those steps sequential lets the operator trace a sentence back to its source. During revision the editor can change order and grouping. The renderer preserves facts such as the unconfirmed reopening. [ADK graph routing](https://adk.dev/graphs/routes/) · [Session state](https://adk.dev/sessions/state/)

## Run and inspect

From this directory, authenticate gcloud and Application Default Credentials to the assigned student project. If using an isolated gcloud configuration, export `CLOUDSDK_CONFIG` in the same shell. The agents default to Gemini 3.8 Flash. Set `WORKSHOP_MODEL` to select a different model available in the lab.

```sh
export GOOGLE_CLOUD_PROJECT="$(gcloud config get-value project)"
export GOOGLE_CLOUD_LOCATION=global GOOGLE_GENAI_USE_VERTEXAI=true
uv sync --locked
uv run python -m unittest discover -s tests
uv run adk web
```

Select **app** in Playground. Send the following messages in one session and inspect the Events and State tabs between turns.

1. “Draft a Friday service notice covering reading room hours, staffed pickup, returns and Saturday reopening.”
2. “Shorten it to two sentences and lead with staffed pickup.”
3. “APPROVE”

## Verification

The three-turn Playground session on 2026-12-03 retained all four bulletin facts, led the revision with the pickup cutoff, and returned the approved notice. [Initial draft](evidence/01-draft.jpg) · [Requested revision](evidence/02-revision.jpg) · [Approval](evidence/03-approved.jpg)

An earlier writer accepted an edit claiming that Saturday reopening was confirmed. The current structured revision path kept reopening unconfirmed when tested with that conflicting edit. A four-turn live ADK run using Gemini 3.6 Flash checked all three draft stages, confirmed the layout editor led with staffed pickup, and verified that approval returned the revision byte for byte and cleared the review flag. Asking for regular weekday hours then started a fresh notice in the same session. [Four-turn runner exchange](evidence/revalidation.json) · [Corrected factual edit](evidence/04-factual-edit.jpg) · [Offline regression](tests/test_revision.py)
