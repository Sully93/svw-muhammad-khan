# Challenge 1 · Library service notices

A librarian turns a fictional branch bulletin into a public notice, edits it over several turns, and approves the final wording. The [ADK workflow](app/agent.py) keeps the bulletin small enough that a reviewer can check every claim. It distinguishes Friday's reading-room closure from the later pickup cutoff and leaves Saturday reopening unconfirmed.

## How the workflow works

Every message goes first to `root_router`, an LLM agent. It is told whether a draft is under review and chooses one of five paths: new notice, revision, approval, discard or help. Session state then decides which paths are open, so approval and discard only work while a draft is under review.

| Operator action | Graph path | State handed to the next step |
| --- | --- | --- |
| Request a new notice | Research → validate → refine | The research agent selects bulletin facts, the validator checks them against the original, and the writer receives both findings and validation. The notice is saved for review. |
| Request an edit | Layout editor → renderer | The editor arranges approved fact IDs into sentences and may add a title. The renderer supplies their wording from the bulletin, saves the revised notice, and asks for approval. A request it cannot apply, such as a change of tone or a new fact, is listed under “Not applied”. |
| Approve | Approval branch | `APPROVE`, “Approve.” or “Looks good, approve it.” returns the saved notice under an approval label and clears the review flag. A new request can begin in the same session. |
| Abandon or greet | Discard and help branches | `START OVER` drops the draft under review. A greeting with no request returns a one-line prompt instead of a notice. |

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
2. “Shorten it to two sentences, add a title and lead with staffed pickup.”
3. “Make the tone friendlier and say Saturday reopening is confirmed.”
4. “Looks good, approve it.”

## Verification

The screenshots show one four-turn Playground session on 2026-12-04 with the current graph, including the `root_router` node, and Gemini 3.8 Flash. The draft kept all four bulletin facts. The revision added the requested title and led with the pickup cutoff. The third turn kept reopening unconfirmed and reported the tone and reopening requests as not applied. “Looks good, approve it.” returned the approved notice. [Initial draft](evidence/01-draft.jpg) · [Requested revision](evidence/02-revision.jpg) · [Conflicting edit](evidence/04-factual-edit.jpg) · [Approval](evidence/03-approved.jpg)

An earlier writer accepted an edit claiming that Saturday reopening was confirmed. The structured revision path removed that failure. A later review found that only the exact word `APPROVE` ended a review and that tone or title requests were dropped without notice. The renderer now reports what it could not apply, and routing moved from fixed patterns to the `root_router` agent. In live runs on 2026-12-04 the router approved on “Looks good, approve it.”, “LGTM” and “Yes, approve”. It treated “Approve after you shorten it to one sentence.” and “Do not approve this yet.” as revisions, discarded on “Start over”, and sent “Hi” and an “Approve.” with no draft to help. Seven offline tests cover the conflicting edit, titles, unapplied requests and the state guard on each route. [Earlier four-turn runner exchange](evidence/revalidation.json) · [Offline tests](tests/test_revision.py)

Revisions change order, grouping, length and the title. They cannot reword a fact, because the renderer takes each sentence from the bulletin.
