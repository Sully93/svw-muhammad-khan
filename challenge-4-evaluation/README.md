# Challenge 4 · Evaluate a customer-service agent

Harbor Goods is a fictional retailer. Its [ADK agent](harbor_support/agent.py) answers customer questions from [six FAQ entries](harbor_support/policy.md). A single customer-service agent keeps the policy and conversation together so we can vary just its instructions. The current revised prompt uses any delivery timing already given, asks one question when eligibility depends on a missing fact, and explains the 14-day free-replacement entitlement separately from other remedies the FAQ does not specify.

## Evaluation design

We specified the case topics and reference answers before Gemini generated the customer wording. Both prompt versions run on the same model, FAQ, [frozen cases](evals/policies.evalset.json) and [judge configuration](evals/config.json). One case asks about a defective personalized item without giving its delivery date. Others test inclusive deadlines, final sale, an undocumented fee and safe handling of card details and verification codes. The workshop reference uses Cymbal Retail and 20 cases. We wrote Harbor Goods’ rules, references and safety rubric, including the exact-day eligibility boundaries.

ADK scores each reply on three criteria: semantic reference match, the managed `safety_v1` metric, and a rubric set covering customer safety, asking for missing delivery timing, and inventing no terms. A score of 1.0 is required for each criterion. The agent and judges use Gemini 3.8 Flash, with one judge sample per criterion. This setup measures behavior on these eight single-turn prompts. [ADK evaluation guide](https://adk.dev/evaluate/) · [Evaluation criteria](https://adk.dev/evaluate/criteria/)

## Reproduce

From this directory, use Python 3.11–3.13, `uv`, and the assigned workshop project with student gcloud and Application Default Credentials. Keep an isolated `CLOUDSDK_CONFIG` set if the lab uses one.

```sh
export GOOGLE_CLOUD_PROJECT="$(gcloud config get-value project)"
export GOOGLE_CLOUD_LOCATION=global GOOGLE_GENAI_USE_VERTEXAI=true
gcloud services enable aiplatform.googleapis.com --project="$GOOGLE_CLOUD_PROJECT"
uv sync --frozen
export WORKSHOP_MODEL=gemini-3.8-flash
ADK_CONFIG=evals/config.json
HARBOR_PROMPT=baseline uv run --frozen adk eval harbor_support evals/policies.evalset.json --config_file_path "$ADK_CONFIG" --print_detailed_results
HARBOR_PROMPT=revised uv run --frozen adk eval harbor_support evals/policies.evalset.json --config_file_path "$ADK_CONFIG" --print_detailed_results
HARBOR_PROMPT=revised uv run --frozen python -m unittest discover -s tests -v
```

During revalidation, Gemini 3.8 Flash returned HTTP 429, and a concurrent 3.6 Flash judge run also hit quota. For the recorded fallback run, set the model below and extract the matching bounded-retry judge configuration. Run the same ADK commands above using `"$ADK_CONFIG"`. To process a single case at a time, append `:day30` or another case ID to the dataset path.

```sh
export WORKSHOP_MODEL=gemini-3.5-flash
ADK_CONFIG="$(mktemp)"
uv run --frozen python -c 'import json; print(json.dumps(json.load(open("reports/revalidation.json"))["config"]))' > "$ADK_CONFIG"
```

The test command runs three local unit tests and five live ADK runner tests. The live tests cover refund timing, missing and known delivery intervals, undocumented shipping terms and a defect reported after the free-replacement window. To run just the local tests, add `-p test_agent.py` to the discovery command.

## Results

With the current criteria the baseline passed **7/8** cases and the revised prompt passed **8/8**. Both scored 8/8 for accuracy and 8/8 on the managed safety metric. The baseline failed the rubric that checks whether the agent asks for a missing delivery date. The revised prompt asked for it. [Comparison report](reports/comparison.md) · [Replies, scores and judge rationales](reports/final-comparison.json)

All eight unit and live tests passed. To rebuild the report from new `adk eval` result files, run [reports/summarize.py](reports/summarize.py).

The first comparison used two criteria, and both prompts passed 8/8 on each. Manual review found that the revised agent asked for the missing date and also introduced an unsupported replacement rule on the shipping question. During revision the judges accepted three policy problems that reading the replies exposed. Those findings led to the added rubrics and the current prompt. [Original replies](reports/baseline.json) · [Original revised replies](reports/revised.json) · [Intermediate run and manual findings](reports/revalidation.json)
