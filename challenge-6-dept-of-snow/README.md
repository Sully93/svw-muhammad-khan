# Challenge 6 · Alaska Department of Snow

A storm-response desk for a fictional Alaska agency. An operator can check an exercise road or plow, prepare a dispatch recommendation, draft an alert, ask about current weather, or locate a real place. The log and policies were authored for this exercise. The provided workshop archive contained the slides, and the reference repository ended at Challenge 5.

## Architecture

| Specialist | Source and behavior |
| --- | --- |
| Field dispatch | Reads the requested unit and segment through the ADS MCP server. Retrieves dispatch policy and recommends an assignment for supervisor approval. |
| Road status | Reads the segment, timestamp and reopening status from the operations log and retrieves the relevant procedure. |
| Public communications | Uses a public-field MCP view that drops fleet IDs. Retrieves the public alert procedure and prepares a draft. |
| Current conditions | Uses ADK's built-in Google Search grounding. Real-world conditions and exercise road status are reported separately. |
| Place lookup | Invokes Google's hosted Maps MCP `search_places` method with a Maps-scoped application credential where supported. Reports unavailable lookups explicitly. |

The [root agent](app/agent.py) routes requests using ADK AgentTool. The [stdio MCP server](app/ads_mcp.py) reads the current object from a dedicated Cloud Storage bucket on every request. An operator can update [the synthetic log](backend/operations.json) independently of deployment. The [policy retriever](app/policy.py) uses SQLite FTS5 with stemming and BM25 ranking over the [three exercise procedures](app/policies). Each passage includes its policy ID. A question such as “What approval does OPS-01 require?” goes directly to the retriever, which resolves the ID to the named document. No tool can dispatch plows, change road status, or publish a notice.

## Run in the workshop project

Choose the assigned lab project and authenticate gcloud and Application Default Credentials. From this directory:

```sh
export GOOGLE_CLOUD_PROJECT="$(gcloud config get-value project)"
export GOOGLE_CLOUD_LOCATION=global GOOGLE_GENAI_USE_ENTERPRISE=true
export ADS_BUCKET="$GOOGLE_CLOUD_PROJECT-ads-exercise"
uv sync --frozen --extra eval
gcloud storage buckets create "gs://$ADS_BUCKET" --location=us-central1 --uniform-bucket-level-access
gcloud storage cp backend/operations.json "gs://$ADS_BUCKET/operations.json"
uv run pytest tests/unit
uv run adk eval app evals/storm.evalset.json --config_file_path evals/config.json
```

Grant the runtime identity `roles/storage.objectViewer` on the exercise bucket. Deploy and register with the full resource name of a Gemini Enterprise app in the same lab project:

```sh
agents-cli deploy --region us-central1 --no-confirm-project \
  --update-env-vars "GOOGLE_CLOUD_LOCATION=global,ADS_BUCKET=$ADS_BUCKET"
agents-cli publish gemini-enterprise --registration-type adk \
  --gemini-enterprise-app-id "$GEMINI_ENTERPRISE_APP_ID" \
  --display-name "ADS Storm Desk" \
  --description "Workshop assistant for exercise dispatch, roads, bulletins, weather, and places."
```

## Workshop evidence

The [evaluation report](evidence/report.md) compares baseline and revised runs. [Storm cases](evals/storm.evalset.json) · [Evaluation configuration](evals/config.json) · [Direct MCP results](evidence/mcp.json)

[ADK multi-agent systems](https://adk.dev/agents/multi-agents/) · [ADK MCP tools](https://adk.dev/tools-custom/mcp-tools/) · [Google Maps MCP](https://developers.google.com/maps/ai/maps-experience-agent-tools/reference/mcp) · [ADK evaluation](https://adk.dev/evaluate/) · [ADK deployment](https://adk.dev/deploy/agent-runtime/)

In the student workspace, the closure reply identified the log timestamp, explained why reopening was unconfirmed and cited ROAD-02. The public bulletin for SOUTH-2 included the single-lane restriction, supervisor approval status and COMMS-03. [Enterprise registration](evidence/registration.jpg) · [Road status](evidence/workspace-road.jpg) · [Public bulletin](evidence/workspace-bulletin.jpg)

Google Maps place search succeeded in Agent Runtime using its attached identity and the Maps-specific scope. The Qwiklabs student's local token could list tools but received HTTP 403 when calling place search. [Runtime Maps response and status](evidence/maps-runtime.json)
