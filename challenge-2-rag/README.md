# Challenge 2 · Nightjar Repair Collective

The fictional Nightjar Repair Collective runs an Oregon community repair desk. A visitor may need an internal pickup deadline, a public Oregon agency recycling resource, or both. The router delegates internal questions to a private Agent Search specialist and independently public questions to a Google Search specialist. An internal question with missing evidence remains unanswered unless the question also has a meaningful public component.

## Private corpus and setup

Gemini 3.8 Flash generated all [six Nightjar procedure cards](corpus/) for this challenge on 2026-12-03. The generation request specified the fictional collective and six topics, asked for invented places and measurable limits, and excluded real identifiers and repair instructions. The checked-in text is the exact corpus for replication. The private index contains the booking, pickup, parts reservation, orientation, cancellation and loan-tool procedures.

1. Select the lab project using the student account and configure Application Default Credentials. Enable Agent Platform, Discovery Engine, and Cloud Storage.
2. Upload `corpus/nightjar-*.txt` to a dedicated prefix in a private Cloud Storage bucket. Create a global **unstructured** Agent Search data store for search and import that prefix as content. Wait for the records to become searchable.
3. From this directory, start the Playground:

```sh
export GOOGLE_CLOUD_PROJECT="$(gcloud config get-value project)"
export GOOGLE_CLOUD_LOCATION=global GOOGLE_GENAI_USE_VERTEXAI=true
export WORKSHOP_MODEL=gemini-3.6-flash
export DISCOVERY_ENGINE_DATASTORE_FULL_NAME="projects/${GOOGLE_CLOUD_PROJECT}/locations/global/collections/default_collection/dataStores/nightjar-repair-desk"
uv sync --locked
uv run adk web
```

Select **nightjar**. The two specialists use separate built-in search tools behind ADK AgentTool. For a mixed request, the router separates the internal question from the question sent to the public specialist. Unconditional parallel fan-out would send unnecessary requests for single-source questions and complicate the private-to-public boundary. [Agent Search](https://adk.dev/integrations/agent-search/) · [Google Search](https://adk.dev/integrations/google-search/) · [ADK tool limitations](https://adk.dev/tools/limitations/)

## Grounding checks

The private specialist exposes the source filename from grounding metadata. The public specialist records its Oregon agency grounding references in state. The router renders clickable web citations from those sources for the current turn. This addressed a defect found during review: a prior model-written Oregon DEQ URL returned 404.

Run `uv run python -m unittest discover -s tests` for the grounding regressions.

On 2026-12-03 the import completed with six successes in six documents. A direct search for the loan-tool return procedure ranked `nightjar-06.txt` first. The [mixed-turn trace](evidence/routing.json) records the private pickup question separately from the public recycling question, the three-business-day answer from `nightjar-02.txt`, and HTTP 200 for all three Oregon DEQ citations.

| Playground check | Evidence |
| --- | --- |
| Private loan-tool procedure | [Nightjar loan-tool answer](evidence/private.jpg) |
| Public recycling program | [Oregon E-Cycles answer](evidence/public.jpg) |
| Mixed pickup and recycling request | [Both specialists](evidence/mixed.jpg) |

The public-only check used the default Gemini 3.8 Flash model. When that model returned temporary capacity errors, the private and mixed checks used Gemini 3.6 Flash via the existing `WORKSHOP_MODEL` setting. Both runs used the same agent code, data store and source-filtering rules.
