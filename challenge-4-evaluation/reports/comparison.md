# Harbor Goods prompt evaluation · 2026-12-03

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
