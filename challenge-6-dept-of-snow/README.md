# Challenge 6 · Alaska Department of Snow

The ADS Storm Desk helps a fictional Alaska agency answer three operator questions: what is happening on a road, which plow is available, and what can we tell residents? Operators use Gemini Enterprise. The exercise has its own operations log and three procedures. Google Search and Maps supply real-world context.

## How we built it

| Specialist | Source and behavior |
| --- | --- |
| Field dispatch | Reads the requested unit and segment through the ADS MCP server, or lists the plows logged as available. Retrieves dispatch policy and recommends an assignment for supervisor approval. |
| Road status | Reads the segment, timestamp and reopening status from the operations log and retrieves the relevant procedure. |
| Public communications | Retrieves public road fields over MCP and the bulletin procedure by ID. Code writes the approval label, observation, restriction and citation. |
| Current conditions | Uses ADK's built-in Google Search grounding. Real-world conditions and exercise road status are reported separately. |
| Place lookup | An ADK `McpToolset` connects to Google's hosted Maps MCP server over Streamable HTTP and exposes `search_places`, authorized as the attached identity with the Maps tools scope. A failed lookup returns a fixed failure message in place of model recall. |

The [root agent](app/agent.py) routes requests using ADK AgentTool. Two MCP servers supply live data. The [ADS stdio MCP server](app/ads_mcp.py) reads the current object from a dedicated Cloud Storage bucket on every request, so an operator can update [the synthetic log](backend/operations.json) independently of deployment. [Google's Maps MCP server](app/maps.py) supplies real places. No tool can dispatch plows, change road status, or publish a notice.

**RAG.** The [three exercise procedures](app/policies) are indexed in an Agent Search data store. The [policy retriever](app/policy.py) sends each question to that store, takes the ranked documents and their source IDs, and returns the indexed text of each match so the answer can cite it. A procedure ID anywhere in a question, as in “What approval does OPS-01 require?”, selects that procedure alone. Without `ADS_POLICY_DATASTORE` the retriever falls back to a local SQLite index over the packaged copies, which the unit tests use.

The duty supervisor authorizes dispatch and public release. The operator gets a recommendation or a labeled draft. Giving communications its own public view prevents a bulletin from picking up the fleet identifiers used by dispatch. A segment without a matching record has no verified status. A backend that cannot be read is reported as a failed read, never as a missing segment. The root removes any link that this turn's tools did not return.

We tried adding a second agent to review every public bulletin. The initial reviewer detected four planted errors and challenged three accurate controls. With clearer instructions it accepted all five saved second-round drafts and added a median five seconds. The writer and reviewer also missed an unsupported claim about ongoing maintenance in the initial test. For these structured records, one agent plus a renderer gives us direct checks on what residents see. [Paired experiment and decision](evidence/report.md#bulletin-writer-and-reviewer-experiment--2026-12-03)

## Run in the workshop project

Choose the assigned lab project and authenticate gcloud and Application Default Credentials. From this directory:

```sh
export GOOGLE_CLOUD_PROJECT="$(gcloud config get-value project)"
export GOOGLE_CLOUD_LOCATION=us GOOGLE_GENAI_USE_ENTERPRISE=true
export WORKSHOP_MODEL=gemini-3.1-flash-lite
export ADS_BUCKET="$GOOGLE_CLOUD_PROJECT-ads-exercise"
STORES="projects/$GOOGLE_CLOUD_PROJECT/locations/global/collections/default_collection/dataStores"
export ADS_POLICY_DATASTORE="$STORES/ads-procedures"
uv sync --frozen --extra eval
# For a new lab project, provision the exercise data once.
gcloud storage buckets create "gs://$ADS_BUCKET" --location=us-central1 --uniform-bucket-level-access
gcloud storage cp backend/operations.json "gs://$ADS_BUCKET/operations.json"
for f in app/policies/*.md; do
  gcloud storage cp --content-type=text/plain "$f" "gs://$ADS_BUCKET/policies/$(basename "$f" .md).txt"
done
API="https://discoveryengine.googleapis.com/v1/$STORES"
AUTH=(-H "Authorization: Bearer $(gcloud auth print-access-token)" -H "X-Goog-User-Project: $GOOGLE_CLOUD_PROJECT" -H "Content-Type: application/json")
curl -X POST "${AUTH[@]}" "$API?dataStoreId=ads-procedures" \
  -d '{"displayName":"ADS procedures","industryVertical":"GENERIC","solutionTypes":["SOLUTION_TYPE_SEARCH"],"contentConfig":"CONTENT_REQUIRED"}'
curl -X POST "${AUTH[@]}" "$API/ads-procedures/branches/default_branch/documents:import" \
  -d "{\"gcsSource\":{\"inputUris\":[\"gs://$ADS_BUCKET/policies/*.txt\"],\"dataSchema\":\"content\"},\"reconciliationMode\":\"FULL\"}"
# Indexing took about ten minutes in the lab. Then:
uv run pytest tests/unit tests/integration
judge_config="$(mktemp)"
jq --arg model "$WORKSHOP_MODEL" '.criteria[].judge_model_options.judge_model = $model' evals/config.json > "$judge_config"
uv run adk eval app evals/storm.evalset.json --config_file_path "$judge_config"
```

Grant the runtime identity `roles/storage.objectViewer` on the exercise bucket and `roles/discoveryengine.viewer` on the project. Deploy and register with the full resource name of a Gemini Enterprise app in the same lab project:

```sh
agents-cli deploy --region us-central1 --no-confirm-project \
  --update-env-vars "GOOGLE_CLOUD_LOCATION=$GOOGLE_CLOUD_LOCATION,WORKSHOP_MODEL=$WORKSHOP_MODEL,ADS_BUCKET=$ADS_BUCKET,ADS_POLICY_DATASTORE=$ADS_POLICY_DATASTORE"
agents-cli publish gemini-enterprise --registration-type adk \
  --gemini-enterprise-app-id "$GEMINI_ENTERPRISE_APP_ID" \
  --display-name "ADS Storm Desk" \
  --description "Workshop assistant for exercise dispatch, roads, bulletins, weather, and places."
```

## Workshop evidence

The [evaluation report](evidence/report.md) compares baseline and revised runs. [Storm cases](evals/storm.evalset.json) · [Evaluation configuration](evals/config.json) · [Direct MCP results](evidence/mcp.json)

The original configuration uses Gemini 3.8 Flash. The command above uses the selected agent model for both judges and keeps the original file intact. The lab returned repeated capacity errors on 3.8 and 3.6. All 25 unit and integration tests passed with Gemini 3.1 Flash Lite on the US endpoint, including streamed replies, HTTP and A2A. [Additional public bulletin checks](evidence/bulletin-revalidation.json) · [Live weather answer and NWS cross-check](evidence/weather-revalidation.json)

[ADK multi-agent systems](https://adk.dev/agents/multi-agents/) · [ADK MCP tools](https://adk.dev/tools-custom/mcp-tools/) · [Google Maps MCP](https://developers.google.com/maps/ai/maps-experience-agent-tools/reference/mcp) · [ADK evaluation](https://adk.dev/evaluate/) · [ADK deployment](https://adk.dev/deploy/agent-runtime/)

In the student workspace, the closure reply identified the log timestamp, explained why reopening was unconfirmed and cited ROAD-02. The public bulletin for SOUTH-2 included the single-lane restriction, supervisor approval status and COMMS-03. It also returned the Anchorage Museum's address and Maps link through the Maps MCP server, and current Anchorage conditions from weather.gov through Google Search. [Enterprise registration](evidence/registration.jpg) · [Road status](evidence/workspace-road.jpg) · [Public bulletin](evidence/workspace-bulletin.jpg) · [Maps lookup](evidence/workspace-maps.jpg) · [Live conditions](evidence/workspace-weather.jpg)

Google Maps place search succeeded in Agent Runtime using its attached identity and the Maps-specific scope. The Qwiklabs student's local token could list tools but received HTTP 403 when calling place search. [Runtime Maps response and status](evidence/maps-runtime.json)

The final deployment passed three fresh checks. Maps returned the Anchorage Museum, OPS-01 identified the duty supervisor, and the root used only the public specialist for a SOUTH-2 bulletin. In Gemini Enterprise, a stale flyer claiming two lanes at 6 a.m. produced a draft citing the verified single cleared lane at 8 a.m. [Deployed replies and tool calls](evidence/runtime-revalidation.json) · [Final workspace conversation](evidence/workspace-bulletin-revalidation.jpg)

A pre-submission review on 2026-12-03 moved procedure retrieval to an Agent Search data store, put Maps behind an ADK `McpToolset`, added the available-plows tool and fixed five behaviour bugs found with held-out prompts. The first lab project ran out of model quota, so on 2026-12-04 the final code was rebuilt in a second lab project. There all 36 tests passed, the nine evaluation cases passed both criteria, and the deployed agent passed the held-out checks. The agent is registered and enabled in that project's Gemini Enterprise app, where it listed PLOW-09 as available, reported NORTH-1 closed with ROAD-02 quoted, and drafted the SOUTH-2 bulletin. [Findings, fixes and scores](evidence/report.md#pre-submission-review--2026-12-03) · [Evaluation replies](evidence/storm-review.json) · [Deployed replies](evidence/runtime-review.json) · [Deployments](evidence/deployment.jpg) · [Registration](evidence/registration.jpg)

Later on 2026-12-04 the same code was deployed and registered in a third lab project so that every current screenshot comes from one deployment. Direct calls to that runtime answered the Maps, weather, road-status, available-plow and procedure questions. Two procedure lookups failed in the first minute after the access grant and passed on retry. In the Gemini Enterprise workspace one conversation covered the Maps lookup, live conditions, NORTH-1 and the SOUTH-2 bulletin. The deployment, registration and four workspace screenshots linked above are from that lab. `workspace-bulletin-revalidation.jpg` is from the first. [Deployed replies from all three labs](evidence/runtime-review.json)
