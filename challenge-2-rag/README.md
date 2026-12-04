# Challenge 2 · Nightjar Repair Collective

The fictional Nightjar Repair Collective runs an Oregon community repair desk. A visitor may need an internal pickup deadline, a public Oregon agency recycling resource, or both. The router delegates internal questions to a private Agent Search specialist and public or live questions to a Google Search specialist. An internal question with missing evidence remains unanswered unless the question also has a meaningful public component.

## How the desk answers

| Request | Route | Source the visitor sees |
| --- | --- | --- |
| Nightjar pickup, bookings, or tool loans | Private specialist → managed Agent Search data store | Procedure card filename from retrieval metadata |
| State recycling program, weather or other public fact | Public specialist → Google Search | Links from search grounding metadata, Oregon agencies first |
| Internal rule plus public option | Router gives each specialist its part of the request | Internal facts and public guidance with separate sources |

The router uses the two specialists as tools so it can ask one or both and compose a single reply. It sends the public specialist only the public portion. [Router and source callbacks](nightjar/agent.py) · [Agent Search](https://adk.dev/integrations/agent-search/) · [Google Search](https://adk.dev/integrations/google-search/) · [ADK tool limitations](https://adk.dev/tools/limitations/)

## Private corpus and setup

Gemini 3.8 Flash generated all [six Nightjar procedure cards](corpus/) for this challenge on 2026-12-03. This follows slide 31’s suggestion to invent a case study and have Gemini create its RAG data. The generation request specified the fictional collective and six topics, asked for invented places and measurable limits, and excluded real identifiers and repair instructions. The checked-in text is the exact corpus for replication. The private index contains the booking, pickup, parts reservation, orientation, cancellation and loan-tool procedures.

1. Select the lab project using the student account and configure Application Default Credentials. Enable Agent Platform, Discovery Engine, and Cloud Storage.
2. Upload `corpus/nightjar-*.txt` to a dedicated prefix in a private Cloud Storage bucket. Create a global **unstructured** Agent Search data store for search and import that prefix as content. Wait for the records to become searchable.
3. From this directory, start the Playground.

```sh
export GOOGLE_CLOUD_PROJECT="$(gcloud config get-value project)"
export GOOGLE_CLOUD_LOCATION=global GOOGLE_GENAI_USE_VERTEXAI=true
export WORKSHOP_MODEL=gemini-3.5-flash  # optional fallback when the default returns HTTP 429
export DISCOVERY_ENGINE_DATASTORE_FULL_NAME="projects/${GOOGLE_CLOUD_PROJECT}/locations/global/collections/default_collection/dataStores/nightjar-repair-desk"
uv sync --locked
uv run adk web
```

Select **nightjar** and ask “How long do I have to pick up a repaired device after notification, and which Oregon state program helps recycle electronics?” Inspect the two tool calls and their arguments in the Events tab.

## Grounding checks

The private specialist exposes the source filename from grounding metadata. The public specialist records its grounding references in state, with Oregon agency pages first and repeated publishers numbered. The router renders clickable web citations from those sources for the current turn. An answer with no grounding source is withheld. An earlier reply contained a model-written Oregon DEQ URL that returned 404. Taking URLs from grounding metadata corrected that issue.

An earlier version kept only oregon.gov sources, so a weather or federal question was refused. The current public specialist answers any public question that Google Search can ground. On 2026-12-03 it answered “Is it going to rain in Portland, Oregon today?” from weather.gov and an EPA battery-recycling question from epa.gov. The mixed pickup and recycling question still listed three oregon.gov pages first.

Run `uv run python -m unittest discover -s tests` for the seven grounding tests.

On 2026-12-03 the import completed with six successes in six documents. A direct search for the loan-tool return procedure ranked `nightjar-06.txt` first. The [mixed-turn trace](evidence/routing.json) records the private pickup question separately from the public recycling question, the three-business-day answer from `nightjar-02.txt`, and HTTP 200 for all three Oregon DEQ citations.

| Playground check | Evidence |
| --- | --- |
| Private loan-tool procedure | [Nightjar loan-tool answer](evidence/private.jpg) |
| Public recycling program | [Oregon E-Cycles answer](evidence/public.jpg) |
| Live public question | [Portland weather answer](evidence/public-live.jpg) |
| Mixed pickup and recycling request | [Both specialists](evidence/mixed.jpg) |

The four screenshots show the current code on 2026-12-04 in a second lab project, with the data store rebuilt from the checked-in cards and the default Gemini 3.8 Flash model. The earlier checks below ran in the first lab.

The public-only check used the default Gemini 3.8 Flash model. When that model returned temporary capacity errors, the private and mixed checks used Gemini 3.6 Flash via the existing `WORKSHOP_MODEL` setting. Both runs used the same agent code, data store and source-filtering rules.

A later four-turn run on Gemini 3.6 Flash checked the public program, an unlisted gift certificate price, private tool returns and mixed pickup/recycling in one session. The price check tried two private queries, reported that the cards give no price and cleared the preceding public citations. The mixed public query contained no Nightjar details. Every provided link resolved to an Oregon DEQ page with HTTP 200. A fresh index check listed all six files and again ranked the loan-tool card first. [Four-turn results](evidence/routing.json)
