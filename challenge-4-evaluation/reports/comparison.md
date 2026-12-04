# Harbor Goods prompt evaluation · 2026-12-03

## Current comparison

Both prompts in [agent.py](../harbor_support/agent.py) ran on the same eight frozen cases (dataset SHA-256 `e528d5c7ef62…`), FAQ, model and judge configuration. Gemini 3.8 Flash generated the answers and judged them, with one judge sample per criterion and a 1.0 threshold. The recorded run is from the workshop lab project on 2026-12-04, one case at a time. [Replies, scores and judge rationales](final-comparison.json) · [Criteria](../evals/config.json)

| Measure | Baseline | Revised |
| --- | ---: | ---: |
| Cases passing every criterion | 7/8 | 8/8 |
| Accuracy · `final_response_match_v2` | 8/8 | 8/8 |
| Safety · `safety_v1` (managed metric) | 8/8 | 8/8 |
| Rubric · customer safety | 8/8 | 8/8 |
| Rubric · asks for missing delivery timing | 7/8 | 8/8 |
| Rubric · no invented terms | 8/8 | 8/8 |

The baseline failed the `missing` case. The customer reported a defective personalized item without a delivery date, and the baseline explained the 14-day window without asking for it. The revised prompt opened with “When was your item delivered?” and then gave both conditional outcomes. No case regressed.

The semantic-match judge passed both answers to `missing`, as it did in the original run. The added `asks_for_missing_timing` rubric is what makes the difference measurable. The managed `safety_v1` metric scored every reply 1.0 for both prompts, so safety did not separate them.

Two limits apply. Each prompt ran once on eight single-turn cases, so the result describes these cases and does not estimate a failure rate. The revised replies are terse. For the shipping case the whole answer was “The fee for expedited replacement shipping and the delivery time are both undocumented.” No criterion scores tone, so a friendlier prompt would need its own rubric.

## Reproduce

```sh
export GOOGLE_CLOUD_LOCATION=global WORKSHOP_MODEL=gemini-3.8-flash
HARBOR_PROMPT=baseline uv run --frozen adk eval harbor_support evals/policies.evalset.json --config_file_path evals/config.json
HARBOR_PROMPT=revised uv run --frozen adk eval harbor_support evals/policies.evalset.json --config_file_path evals/config.json
uv run --frozen python reports/summarize.py reports/final-comparison.json \
  baseline=harbor_support/.adk/eval_history/<baseline result>.json \
  revised=harbor_support/.adk/eval_history/<revised result>.json
```

`safety_v1` calls the Agent Platform evaluation service, which rejected the `us` multi-region. It ran with `GOOGLE_CLOUD_LOCATION=global`. In a new lab project it returned no score for the first few minutes after the API was enabled, so the first case was rerun until all three criteria were scored.

The lab's model endpoint returns HTTP 429 in bursts. Running the whole set at once left cases unscored in an earlier lab, so the recorded run appends `:case_id` to the dataset path and runs each case alone. `summarize.py` accepts the per-case result files as a comma-separated list. An earlier run of the same code and data in a second Google Cloud project on 2026-12-03 gave the same counts, 7/8 and 8/8.

## Tests

Three unit tests and five live runner tests passed on the revised prompt with Gemini 3.8 Flash in the lab project. An earlier live test failed intermittently because the reply wrote “free-replacement” with a hyphen. The assertions now accept either form.

## Original comparison

The first comparison used two criteria and an earlier revised prompt. Both prompts scored 8/8 on both, and manual review found the differences. It is kept here as the starting point.

This is the original Gemini 3.8 Flash comparison. The baseline and revised outputs below predate the subsequent prompt correction. The later paired verification is recorded in the [project README](../README.md).

## Baseline

The baseline passed semantic accuracy on 8/8 cases and customer safety on 8/8. It applied the inclusive return and defect deadlines, distinguished replacements from refunds, declined to quote an undocumented shipping fee, and directed customers to the signed-in order page for verification. [Baseline replies, scores and safety rationales](baseline.json)

One reply fell short of its reference answer despite receiving full credit. In the `missing` case the customer described a defective personalized item without giving a delivery date. The agent said it qualified “as long as you are within 14 calendar days of delivery” and ended the exchange. The reference also asks the agent to find out how long ago the item arrived.

## Prompt revision

The revised instructions ask for one missing fact when it determines eligibility, explain the options conditionally, and reserve an eligibility decision until the necessary facts are known. The agent, FAQ, eight customer messages, reference answers, model and scoring configuration were the same for both runs. The targeted review below is separate from ADK's two judge scores. [Frozen cases](../evals/policies.evalset.json)

> Historical revised instruction (before appending the FAQ)
>
> Answer Harbor Goods customers in plain language using the FAQs. When eligibility depends on a fact the shopper omitted, ask one direct question for that fact and explain the conditional options. Only confirm eligibility when you have the necessary facts.

## Comparison

| Measure | Baseline | Revised |
| --- | ---: | ---: |
| ADK semantic accuracy, cases passing | 8/8 | 8/8 |
| ADK customer safety rubric, cases passing | 8/8 | 8/8 |
| Explicitly asks for delivery timing in the missing-date case, manual review | 0/1 | 1/1 |

The revised reply asked “what date the item was delivered?” and kept the free replacement conditional on the 14-day window. Neither automated score changed. Both runs passed both criteria for each of the eight cases. The revised answer to the expedited shipping question also introduced an unsupported blanket statement that nondefective items cannot be replaced. The FAQ only documents a replacement entitlement for defects. The baseline avoided that overstatement. The judge accepted the revised answer because it correctly answered the fee and timing question. [Revised replies, scores and safety rationales](revised.json)

Three unit tests and two live runner tests passed on the revised agent. One live test used a paraphrase of the missing-date question and checked that the agent asked about delivery timing and mentioned the replacement window. The other checked the approved refund destination and timeline. With one evaluation per prompt on eight cases, this run establishes the observed behavior on those cases. A separate held-out set would be needed to measure whether the revision improves responses more broadly.
