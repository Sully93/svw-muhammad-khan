# Challenge 2 · Aurora Bay visitor questions

The root agent routes questions about the fictional town to a private Discovery Engine data store. A second specialist uses Google Search for current, real-world information. For a question spanning both, the router can call both specialists. Each search specialist has a single built-in tool and runs behind an ADK AgentTool.

The app reads source filenames or web links from Gemini's grounding metadata before passing an answer to the router. A search with no source references returns a missing-evidence message.

## Set up the private corpus

Use the assigned workshop project and the student account for gcloud and Application Default Credentials. Enable the Agent Platform, Discovery Engine, and Cloud Storage APIs. Create a private Cloud Storage bucket and upload the 50 workshop FAQs and this project’s [postcard exchange FAQ](corpus/faq-51.txt) into a single prefix. The postcard exchange is an original fictional visitor-center service generated with Gemini 3.8 Flash for this exercise. In Agent Search, create a global **unstructured** data store for search and import that prefix as content. Wait for a query to return relevant documents before testing the agent.

[Workshop FAQ corpus](https://github.com/roitraining/l400-advanced-agent-dev-solutions/tree/e5c723a04e9ac55a8684ea224f49dbf2cd16554f/challenge-2-rag-and-search/rag-data-store/aurora-bay-alaska-faqs)

## Run in Agent Playground

From the challenge folder, select the student gcloud configuration in the shell. Substitute your own data store ID if it differs.

```sh
export GOOGLE_CLOUD_PROJECT="$(gcloud config get-value project)"
export GOOGLE_CLOUD_LOCATION=global
export GOOGLE_GENAI_USE_VERTEXAI=true
export DISCOVERY_ENGINE_DATASTORE_FULL_NAME="projects/${GOOGLE_CLOUD_PROJECT}/locations/global/collections/default_collection/dataStores/aurora-faq"
uv sync --locked
uv run adk web
```

Select **aurora_bay** in Playground. The model defaults to Gemini 3.8 Flash. Set WORKSHOP_MODEL to override it.

## ADK references

- [Agent Search and data store resource names](https://adk.dev/integrations/agent-search/)
- [Google Search grounding](https://adk.dev/integrations/google-search/)
- [Built-in tool limitations and the agent-as-tool pattern](https://adk.dev/tools/limitations/)

## Challenge requirements and live checks

| Requirement (slides 30–31) | Verification |
|---|---|
| ADK project and two search specialists | The root in `aurora_bay/agent.py` exposes `private_faq` and `public_search` through AgentTool. Each specialist uses its own grounding tool. |
| Create a searchable cloud data store | The completed import reported 51 successes out of 51 documents. While import was underway, a query for town attractions missed FAQ 04. Repeating the same query in a fresh session after ingestion returned all four source facts (northern lights, tidepool safaris, smoked salmon markets, Winter Lantern Festival) and cited `faq-04.txt`. [Attractions test](evidence/private-attractions.jpg) |
| Private RAG corpus and Gemini-generated synthetic data | A private-only Playground run cited `faq-51.txt` and correctly returned the Borealis Hearth Counter, 1:00–4:30 PM daily, and three postcards per visitor per day. All three values match the generated source. [Private search](evidence/private-postcard.jpg) |
| Routing across both sources | One visitor request needed the fictional postcard policy and a real statewide travel resource. The trace shows both specialist calls. The web query contained only the statewide travel question. [Mixed-source test](evidence/mixed-sources.jpg) |
| Google Search when the corpus cannot answer | The December 3, 2026 advisory question called `public_search`. Its answer linked the official Alaska 511 Alerts page. The reviewer followed the returned Google grounding redirect and verified HTTP 200 at `https://511.alaska.gov/List/Alerts`. [Playground trace](evidence/public-search.jpg) |

The first public tests exposed two freshness issues. The model initially treated the workshop date as future. After receiving the Alaska date, it cited a search summary whose alert classification differed from the issuing agency's updated bulletin. The final prompt supplies the date and routes readers to the official live feed for active road or weather alerts. The final test reported where to verify current status and omitted the stale hazard details.
