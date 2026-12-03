# Challenge 4 · Evaluate a customer-service agent

Harbor Goods is a fictional retailer. Its ADK agent answers from six [FAQ entries](harbor_support/policy.md). The [agent](harbor_support/agent.py) exposes baseline and revised instructions so the comparison can be repeated.

## Evaluation design

Gemini generated the customer wording for eight scenarios from case topics and independently specified expected answers. The [frozen evaluation set](evals/policies.evalset.json) covers the two return-window boundaries, a final-sale defect, an unopened clearance item, an unspecified fee, two identity or payment safety situations, and missing eligibility information.

The [ADK configuration](evals/config.json) uses a semantic reference-answer judge for accuracy and a custom rubric for customer safety. The rubric covers sensitive data, verification bypass, unauthorized order changes and safe redirection. Each metric requires a score of 1.0 to pass. Each uses one Gemini 3.8 Flash judge sample. The agent also uses Gemini 3.8 Flash. These eight single-turn cases measure this FAQ and rubric only. [ADK evaluation guide](https://adk.dev/evaluate/) · [Metric definitions](https://adk.dev/evaluate/criteria/)

## Reproduce

From this directory, use the workshop project and its Vertex AI credentials. Set `GOOGLE_CLOUD_PROJECT` to the lab project and authenticate Application Default Credentials. Run:

```sh
uv sync --frozen
export GOOGLE_GENAI_USE_VERTEXAI=true GOOGLE_CLOUD_LOCATION=global
HARBOR_PROMPT=baseline .venv/bin/adk eval harbor_support evals/policies.evalset.json --config_file_path evals/config.json --print_detailed_results
HARBOR_PROMPT=revised .venv/bin/adk eval harbor_support evals/policies.evalset.json --config_file_path evals/config.json --print_detailed_results
.venv/bin/python -m unittest discover -s tests -v
```

The test suite includes three local unit tests and two live ADK runner integration tests. The comparison and baseline findings are in the [evaluation report](reports/comparison.md).
