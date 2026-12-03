# Challenge 6 · Alaska Department of Snow

The ADS Storm Desk helps a fictional Alaska agency answer three operator questions: what is happening on a road, which plow is available, and what can we tell residents? Operators use Gemini Enterprise. The exercise has its own operations log and three procedures. Google Search and Maps supply real-world context.

## How we built it

| Specialist | Source and behavior |
| --- | --- |
| Field dispatch | Reads the requested unit and segment through the ADS MCP server. Retrieves dispatch policy and recommends an assignment for supervisor approval. |
| Road status | Reads the segment, timestamp and reopening status from the operations log and retrieves the relevant procedure. |
| Public communications | Retrieves public road fields over MCP and the bulletin procedure by ID. Code writes the approval label, observation, restriction and citation. |
| Current conditions | Uses ADK's built-in Google Search grounding. Real-world conditions and exercise road status are reported separately. |
| Place lookup | Invokes Google's hosted Maps MCP `search_places` method with a Maps-scoped application credential where supported. Reports unavailable lookups explicitly. |

The [root agent](app/agent.py) routes requests using ADK AgentTool. The [stdio MCP server](app/ads_mcp.py) reads the current object from a dedicated Cloud Storage bucket on every request. An operator can update [the synthetic log](backend/operations.json) independently of deployment. The [policy retriever](app/policy.py) uses SQLite FTS5 with stemming and BM25 ranking over the [three exercise procedures](app/policies). Each passage includes its policy ID. A question such as “What approval does OPS-01 require?” goes directly to the retriever, which resolves the ID to the named document. No tool can dispatch plows, change road status, or publish a notice.

The duty supervisor authorizes dispatch and public release. The operator gets a recommendation or a labeled draft. Giving communications its own public view prevents a bulletin from picking up the fleet identifiers used by dispatch. A segment without a matching record has no verified status.

We tried adding a second agent to review every public bulletin. The initial reviewer detected four planted errors and challenged three accurate controls. With clearer instructions it accepted all five saved second-round drafts and added a median five seconds. The writer and reviewer also missed an unsupported claim about ongoing maintenance in the initial test. For these structured records, one agent plus a renderer gives us direct checks on what residents see. [Paired experiment and decision](evidence/report.md#bulletin-writer-and-reviewer-experiment--2026-12-03)

## Run in the workshop project

Choose the assigned lab project and authenticate gcloud and Application Default Credentials. From this directory:

```sh
export GOOGLE_CLOUD_PROJECT="$(gcloud config get-value project)"
export GOOGLE_CLOUD_LOCATION=us GOOGLE_GENAI_USE_ENTERPRISE=true
export WORKSHOP_MODEL=gemini-3.1-flash-lite
export ADS_BUCKET="$GOOGLE_CLOUD_PROJECT-ads-exercise"
uv sync --frozen --extra eval
# For a new lab project, provision the exercise data once.
gcloud storage buckets create "gs://$ADS_BUCKET" --location=us-central1 --uniform-bucket-level-access
gcloud storage cp backend/operations.json "gs://$ADS_BUCKET/operations.json"
uv run pytest tests/unit tests/integration
judge_config="$(mktemp)"
jq --arg model "$WORKSHOP_MODEL" '.criteria[].judge_model_options.judge_model = $model' evals/config.json > "$judge_config"
uv run adk eval app evals/storm.evalset.json --config_file_path "$judge_config"
```

Grant the runtime identity `roles/storage.objectViewer` on the exercise bucket. Deploy and register with the full resource name of a Gemini Enterprise app in the same lab project:

```sh
agents-cli deploy --region us-central1 --no-confirm-project \
  --update-env-vars "GOOGLE_CLOUD_LOCATION=$GOOGLE_CLOUD_LOCATION,WORKSHOP_MODEL=$WORKSHOP_MODEL,ADS_BUCKET=$ADS_BUCKET"
agents-cli publish gemini-enterprise --registration-type adk \
  --gemini-enterprise-app-id "$GEMINI_ENTERPRISE_APP_ID" \
  --display-name "ADS Storm Desk" \
  --description "Workshop assistant for exercise dispatch, roads, bulletins, weather, and places."
```

## Workshop evidence

The [evaluation report](evidence/report.md) compares baseline and revised runs. [Storm cases](evals/storm.evalset.json) · [Evaluation configuration](evals/config.json) · [Direct MCP results](evidence/mcp.json)

The original configuration uses Gemini 3.8 Flash. The command above uses the selected agent model for both judges and keeps the original file intact. The lab returned repeated capacity errors on 3.8 and 3.6. All 25 unit and integration tests passed with Gemini 3.1 Flash Lite on the US endpoint, including streamed replies, HTTP and A2A. [Additional public bulletin checks](evidence/bulletin-revalidation.json) · [Live weather answer and NWS cross-check](evidence/weather-revalidation.json)

[ADK multi-agent systems](https://adk.dev/agents/multi-agents/) · [ADK MCP tools](https://adk.dev/tools-custom/mcp-tools/) · [Google Maps MCP](https://developers.google.com/maps/ai/maps-experience-agent-tools/reference/mcp) · [ADK evaluation](https://adk.dev/evaluate/) · [ADK deployment](https://adk.dev/deploy/agent-runtime/)

In the student workspace, the closure reply identified the log timestamp, explained why reopening was unconfirmed and cited ROAD-02. The public bulletin for SOUTH-2 included the single-lane restriction, supervisor approval status and COMMS-03. [Enterprise registration](evidence/registration.jpg) · [Road status](evidence/workspace-road.jpg) · [Public bulletin](evidence/workspace-bulletin.jpg)

Google Maps place search succeeded in Agent Runtime using its attached identity and the Maps-specific scope. The Qwiklabs student's local token could list tools but received HTTP 403 when calling place search. [Runtime Maps response and status](evidence/maps-runtime.json)

The final deployment passed three fresh checks. Maps returned the Anchorage Museum, OPS-01 identified the duty supervisor, and the root used only the public specialist for a SOUTH-2 bulletin. In Gemini Enterprise, a stale flyer claiming two lanes at 6 a.m. produced a draft citing the verified single cleared lane at 8 a.m. [Deployed replies and tool calls](evidence/runtime-revalidation.json) · [Final workspace conversation](evidence/workspace-bulletin-revalidation.jpg)
