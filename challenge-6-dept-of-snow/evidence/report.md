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
