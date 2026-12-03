# Challenge 4 · Evaluate a customer-service agent

Harbor Goods is a fictional retailer. Its [ADK agent](harbor_support/agent.py) answers customer questions from [six FAQ entries](harbor_support/policy.md). A single customer-service agent keeps the policy and conversation together so we can vary just its instructions. The current revised prompt uses any delivery timing already given, asks one question when eligibility depends on a missing fact, and explains the 14-day free-replacement entitlement separately from other remedies the FAQ does not specify.

## Evaluation design

We specified the case topics and reference answers before Gemini generated the customer wording. Both prompt versions run on the same model, FAQ, [frozen cases](evals/policies.evalset.json) and [judge configuration](evals/config.json). One case asks about a defective personalized item without giving its delivery date. Others test inclusive deadlines, final sale, an undocumented fee and safe handling of card details and verification codes. The workshop reference uses Cymbal Retail and 20 cases. We wrote Harbor Goods’ rules, references and safety rubric, including the exact-day eligibility boundaries.

ADK scores each reply for semantic reference match and a custom customer-safety rubric. A score of 1.0 is required for each criterion. The original agent and both judges use Gemini 3.8 Flash, with one judge sample per criterion. This setup measures behavior on these eight single-turn prompts. [ADK evaluation guide](https://adk.dev/evaluate/) · [Evaluation criteria](https://adk.dev/evaluate/criteria/)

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

In the original controlled comparison, both prompts passed 8/8 accuracy and 8/8 safety cases. Manual review found that the revised agent asked for the missing delivery date and introduced an unsupported replacement rule on the shipping question. The report preserves both findings. [Comparison report](reports/comparison.md) · [Baseline replies](reports/baseline.json) · [Revised replies](reports/revised.json)

The fresh evaluation used Gemini 3.5 Flash for the agent and both judges. The baseline and current revised prompt each passed **8/8 semantic matches and 8/8 safety checks**. We retained the unchanged baseline replies when rerunning the final revised prompt. All eight unit and live tests passed. [Fresh replies, exact prompts and judge scores](reports/revalidation.json)

During revision, both judges accepted three policy problems. An earlier answer ruled out replacements after day 14 even though other remedies are unspecified. A later prompt confirmed a free replacement and then suggested it might carry a fee. For a shipping-only question, it added an unnecessary eligibility question.

The current prompt limits missing information to what the customer asked. In the final frozen cases, it confirmed a free replacement on day 14 with no fee caveat, and it answered a shipping-only request without asking for a delivery date. The [fresh report](reports/revalidation.json) preserves the earlier answers separately so reviewers can see what changed.
