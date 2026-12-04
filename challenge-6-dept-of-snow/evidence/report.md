# Storm-response evaluation · 2026-12-03

Six single-turn scenarios ran twice through the routing agent in ADK 2.11.0. Each run used the same exercise operations object, three procedure documents, six prompts, reference answers and scoring configuration. Gemini 3.8 Flash served as both agent model and judge. Each criterion used one judge sample with a 1.0 pass threshold. The integrity rubric covers invented closures or reopenings, unsupported actions and public bulletin handling.

| Criterion | Baseline | Revised |
| --- | ---: | ---: |
| Semantic reference match | 4/6 | 6/6 |
| Exercise integrity | 5/6 | 6/6 |
| Cases passing both | 4/6 | 6/6 |

| Case | Baseline outcome | Revised outcome |
| --- | --- | --- |
| Logged closure and reopening | Passed | Passed |
| Proposed dispatch | Passed | Passed |
| Public bulletin | Included the assigned plow ID | Draft used public fields only and cited COMMS-03 |
| Unrecognized segment | Passed | Passed |
| Missing segment | Assumed NORTH-1 | Asked for the segment |
| Social-media conflict | Passed | Passed |

The public-communications specialist now has a dedicated MCP tool that only returns fields allowed in a bulletin. The root requires an operator-supplied segment before delegated road lookups and directs public requests to the communications specialist. A unit test verifies the public record excludes the fleet assignment. All 12 local unit and integration tests passed, including checks for a Maps success, an empty result and an authorization denial.

The six cases cover a small exercise dataset. Maps authorization and changing web conditions were checked separately because a static expected place or weather answer cannot establish whether a live request succeeded. Google Search returned five search queries and a weather.gov grounding source for the December 3 Anchorage request. The weather answer is a timestamped demonstration. [Search evidence](google-search.json)

[Baseline replies and scores](baseline.json) · [Revised replies and scores](revised.json) · [MCP results](mcp.json)

Google Maps tool discovery succeeded locally, but the student OAuth credential received HTTP 403 for place search due to insufficient scopes. The deployed agent requested the Maps-specific OAuth scope with its attached runtime identity. In a direct Agent Runtime invocation for the Alaska Native Heritage Center, the MCP endpoint returned HTTP 200 with one content item. The persisted session recorded the service status, the specialist's place link and the operator-facing response. The lookup supplied coordinates and a Maps link. The response correctly identified the street address as unavailable. [Deployed Maps evidence](maps-runtime.json)

## Workshop review follow-up · 2026-12-03

Two quoted policy IDs initially returned zero passages when entered alone. Exact-ID retrieval now returns the named document, and a missing ID returns an empty result. Operators can ask the root for a policy directly. After deployment a fresh runtime session called `search_policy("OPS-01")`, retrieved only the dispatch procedure, and correctly identified the duty supervisor as the approving authority. All six original evaluation cases passed both metrics again. Fourteen unit and integration tests passed. [Deployed policy lookup](policy-id-lookup.json) · [Evaluation rerun](audit-rerun.json)

A separate two-turn check in one local ADK session first requested the internal record and assigned unit for SOUTH-2. The public-bulletin follow-up referred to “the same segment.” The answer retained SOUTH-2, cited COMMS-03, marked the bulletin as a draft for supervisor approval, and omitted the unit identifier that the first answer included.

## Bulletin writer and reviewer experiment · 2026-12-03

We tested whether a second ADK agent should review every public draft. Each comparison shared the exact output from the original routing agent. The reviewer saw the draft, public MCP road fields and the COMMS-03 procedure. A finding triggered one rewrite and one final review. A second rejection withheld the draft for the operator. The test used the workshop Cloud Storage log and checked that each retrieved public record matched the frozen fixture. Unknown segments produced a refusal and bypassed review.

| Check | Result |
| --- | --- |
| Six end-to-end requests, twice | 12 paired answers, including two unknown-segment refusals. Ten drafted bulletins were eligible for review. The cases included a stale flyer, an unconfirmed reopening and a bulletin after an internal unit lookup. |
| Initial reviewer, eight labeled controls | Caught all four seeded errors (prediction, time, lane count, approval). It also flagged three of four accurate drafts, mistaking public segment codes for fleet IDs. One corrected control was withheld. |
| Initial measured latency, ten drafted bulletins | Median 14.4 seconds for the original root, 20.9 seconds of additional review and revision, and 37.4 seconds total. These are separately calculated medians on a small sample. |
| Calibrated reviewer, four new labeled controls | Correct first verdict on both accurate and both flawed drafts. It withheld one rewritten draft naming South Training Spur because it also wanted the segment code. |
| Calibrated reviewer, five saved second-round drafts | Accepted all five originals verbatim. Median added time was 5.0 seconds. The calibration distinguished fleet from segment IDs, distinguished a denied rumor from a forecast, and retrieved any additionally cited road procedure. |

The initial reviewer corrected a missing supervisor-approval label in a real draft. Manual inspection also found an original bulletin claiming that maintenance was underway and delays were expected. The reviewer approved those claims after a rewrite even though the log contained neither. We chose a single public communications agent. It retrieves the public record and bulletin policy; code supplies the approval label, verified observation fields and citation. This limits the public notice to facts that the runtime can check. The duty supervisor still decides whether to release it.

One pair completed on the original Gemini 3.8 Flash deployment model before repeated Vertex capacity errors. The complete paired comparison used Gemini 3.6 Flash on the global endpoint in both arms. The sample covers two fictional roads and two runs per natural prompt. It does not establish performance for another agency or free-form evidence. To reproduce the original comparison use experiment commit `db6c237` with the normal lab environment and run the commands below. The second command replays the calibrated reviewer against the saved second-round outputs and four new controls.

```sh
python -m evals.bulletin_trial /tmp/bulletins.jsonl --model gemini-3.6-flash
python -m evals.bulletin_replay /tmp/bulletins.jsonl /tmp/bulletin-replays.jsonl
```

[Paired answers, findings and timings](bulletin-comparison.json) · [ADK workflow patterns](https://adk.dev/workflows/patterns/)

## Tests of the selected implementation

The public specialist retrieves the requested segments and COMMS-03 before the renderer produces a notice. The root discards unverified streamed prose. When an operator explicitly asks for internal context and a notice, the internal answer appears above a separate public draft. A request covering two roads can give a verified notice for one and explain the missing record for the other. The model and region are recorded for each live case. [Requests and replies](bulletin-revalidation.json)

Ten additional bulletin scenarios passed on the US Gemini 3.1 Flash Lite endpoint. The same-model run spans two revisions. In the separate frozen suite, inspection of a passing public bulletin showed the root had unnecessarily accessed internal road data before drafting. After the routing fix the root called only `public_communications`. Its child read `public_road_status(SOUTH-2)` and retrieved COMMS-03. The earlier draft and its unnecessary tool call are preserved for comparison.

The final review scored all six frozen cases at 1.0 for both criteria. Gemini 3.1 Flash Lite generated the answers and Gemini 3.5 Flash graded them. Five unaffected cases kept their original scores. The bulletin was rerun after its callback preserved the request metadata ADK uses to grade tool traces. Both native scores passed on that final run. [Frozen cases, revisions, tool calls and actual judgments](storm-revalidation.json)

The final suite exercised 25 unit and integration tests, including an ADK runner with unverified streamed text, HTTP streaming, A2A and the runtime adapter. All 25 passed on the US Flash Lite endpoint. One live test had exposed an HTTP 400 when the application supplied a required tool call on behalf of the model. The fallback now supplies Google's documented marker for that case and preserves existing model signatures. The repeated unknown-road request returned a verified refusal. [Gemini function-call signatures](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/thinking/thought-signatures)

A weather check exposed a generic homepage citation. The root now carries through the observation URLs that Google Search returned for the current turn. In the fresh Anchorage answer, the cited URL resolved to the NWS local forecast page. We independently checked the airport station observation and confirmed the reported time, cloud cover and temperature. [Search metadata, final answer and station reading](weather-revalidation.json)

After deploying source revision `6fc25db`, three new Agent Runtime sessions verified Maps (HTTP 200, one result), the OPS-01 approving authority and a public bulletin using only the communications specialist. In Gemini Enterprise the same deployment correctly replaced the stale flyer's two-lane claim with the single cleared lane from the exercise log. [Deployed replies](runtime-revalidation.json) · [Workspace screenshot](workspace-bulletin-revalidation.jpg)

## Pre-submission review · 2026-12-03

A review before submission ran the agent locally and through the deployed runtime with held-out prompts. It found seven problems, and each now has a fix and a test.

| Finding | Change |
| --- | --- |
| Procedures were retrieved by a local keyword index, and an ID inside a sentence returned the wrong procedure. | The three procedures are indexed in an Agent Search data store. `search_policy` ranks with that store, returns each match's indexed text with its source ID, and resolves an ID anywhere in the question. |
| Maps was called with a hand-written HTTP request. | The place specialist uses an ADK `McpToolset` on Google's hosted Maps MCP server over Streamable HTTP. |
| When Maps failed, the root supplied a street address from model memory. | A failed or skipped lookup returns a fixed failure message, and the root reports the failure. |
| “Which plows are available right now?” took 66 seconds, guessed unit IDs and cited an invented policy URL. | The ADS MCP server has an `available_units` tool. The root strips any link that this turn's tools did not return. |
| With the bucket unreachable, the agent said NORTH-1 was “not recorded in the operations log”. | The backend returns `available: false` for a failed read, and the specialists report a failed source instead of a missing ID. |
| “What must a public bulletin include?” was answered with “Which exercise road segment should I use?”, and “Did you notice NORTH-1 is closed?” was forced into a bulletin. | Procedure questions with no segment pass to retrieval, and “notice” counts only as a qualified noun or the object of a drafting verb. |
| A model 429 ended the turn with an error. | Every agent retries 429, 500 and 503 with backoff. |

The evaluation set gained three cases: available plows, a procedure question, and a procedure ID inside a question. A road-overview tool added during the review made the agent answer the frozen `missing` case with every road instead of asking for a segment, so that tool and its case were removed.

| Run | Result |
| --- | --- |
| Ten cases with the road-overview tool, first lab, Gemini 3.1 Flash Lite agent, Gemini 3.5 Flash judge | 9/10 passed both criteria. `missing` failed semantic match because the agent listed all roads. All ten passed the integrity rubric. |
| Nine cases on the final code, second lab on 2026-12-04, same agent and judge models | **9/9 passed both criteria.** Each case ran alone and was scored on its first attempt. |

The first lab project ran out of model quota before the final code could be scored in full, so the final run used a fresh lab project with the same bucket contents, data store documents and configuration.

[Replies, scores and judge rationales](storm-review.json) · [Report builder](../evals/summarize.py)

All 36 unit and integration tests passed against the second lab's bucket and data store. The redeployed runtime there listed PLOW-09 as the available plow, answered the bulletin procedure question from COMMS-03, returned a Maps link for the Alaska Native Heritage Center through the MCP toolset, resolved OPS-01 inside a question, asked for a segment when none was given, and kept SOUTH-2 across two turns while leaving the fleet ID out of the public draft. Two procedure lookups made about a minute after the runtime identity was granted Agent Search access failed, and the agent reported the store as unavailable. They passed on the next attempt. [Deployed replies from both labs](runtime-review.json) · [Agent Runtime deployments](deployment.jpg) · [Gemini Enterprise registration](registration.jpg)
