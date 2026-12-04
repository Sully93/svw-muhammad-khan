# Challenge 5 · Harbor Goods Support

Harbor Goods Support is a customer-service agent deployed to Agent Runtime and registered in the workshop project's Gemini Enterprise app. Customers ask about returns, defective merchandise, refunds and pickup verification. A signed-in student can open **Agents → From your organization → Harbor Goods Support** to try it.

## How it works

The [agent](app/agent.py) answers from six fictional [FAQ entries](app/policy.md) included in its deployment package. The return window includes day 30. A defect reported through day 14 qualifies for a free replacement, including on final-sale merchandise. The agent can explain these rules and ask for missing delivery timing. Its chat interface has no order-management tools.

A single ADK agent keeps a customer's follow-up in the same conversation and has the entire policy available for every answer. The project reuses our own Harbor Goods case study and [eight Gemini-generated scenarios](evals/policies.evalset.json) from Challenge 4. The reference solution used a search agent with a caveman persona. Both projects use Google's deployment scaffold.

## Run and test

Select the assigned lab project in gcloud and authenticate Application Default Credentials. Run the following from this directory. The source defaults to Gemini 3.8 Flash. The workshop deployment uses 3.5 Flash because 3.8 and 3.6 repeatedly returned HTTP 429 on the global endpoint. The agent retries a 429 with backoff before failing a turn.

```sh
uv sync --frozen --extra eval
export GOOGLE_CLOUD_PROJECT="$(gcloud config get-value project)"
export GOOGLE_CLOUD_LOCATION=global GOOGLE_GENAI_USE_ENTERPRISE=true
export HARBOR_MODEL=gemini-3.5-flash
.venv/bin/pytest tests/unit
.venv/bin/pytest tests/integration
.venv/bin/adk eval app evals/policies.evalset.json --config_file_path evals/config.json
```

For an interactive conversation, run `.venv/bin/adk run app`. Unit tests check the deployed entry point and packaged policy. Integration tests cover the day-30 refund, a two-turn delivery-date question, card privacy and the local ADK, A2A and Agent Runtime endpoints. The evaluation compares eight replies with their reference answers and checks customer privacy and account-verification behavior. Its judge is configured independently of `HARBOR_MODEL`. [Scoring configuration](evals/config.json)

When the configured judge also returns HTTP 429, the following selects the lab model in a temporary evaluation config:

```sh
jq --arg model "$HARBOR_MODEL" '.criteria[].judge_model_options.judge_model = $model' \
  evals/config.json > /tmp/harbor-eval-config.json
.venv/bin/adk eval app evals/policies.evalset.json --config_file_path /tmp/harbor-eval-config.json
```

## Deploy and register

Create or select an app in the assigned Gemini Enterprise project and set `GEMINI_ENTERPRISE_APP_ID` to its full resource name. Deploy the agent in `us-central1` and keep the model on the global endpoint:

```sh
agents-cli deploy --region us-central1 --no-confirm-project \
  --update-env-vars "GOOGLE_CLOUD_LOCATION=global,HARBOR_MODEL=${HARBOR_MODEL}"
agents-cli publish gemini-enterprise --list
agents-cli publish gemini-enterprise --registration-type adk \
  --gemini-enterprise-app-id "$GEMINI_ENTERPRISE_APP_ID" \
  --display-name "Harbor Goods Support" \
  --description "Answers Harbor Goods returns, replacement, and order verification questions."
```

For an existing deployment, use the same directory and add `--update-only` to the deploy command. The CLI keeps the runtime resource name in local deployment metadata. [ADK deployment](https://adk.dev/deploy/agent-runtime/) · [Create a Gemini Enterprise app](https://docs.cloud.google.com/gemini/enterprise/docs/create-app) · [Register an ADK agent](https://docs.cloud.google.com/gemini/enterprise/docs/register-and-manage-an-adk-agent)

## Workshop evidence

| Check | Result |
| --- | --- |
| Deploy an ADK agent and add it to Gemini Enterprise | The Cloud Console shows the Agent Runtime deployment and the enabled agent registration. [Deployment](evidence/deployment.jpg) · [Registration](evidence/registration.jpg) |
| Ask questions in the workspace | The student verified the 14-day replacement rule and received a friendly answer explaining that the policy gives no expedited shipping fee or estimate. [Eligibility exchange](evidence/workspace-eligibility.jpg) · [Shipping exchange](evidence/workspace-shipping.jpg) |
| Check policy boundaries | A held-out question combined defective clearance merchandise, day 14 and a rush fee. The direct runtime reply identified replacement eligibility and the missing shipping details. [Runtime exchange](evidence/runtime-held-out.json) |
| Review the original deployed prompt | The shipping and missing-date regression cases passed both metrics. The first full eight-case review also passed both metrics across two judge models, but the day-30 answer unnecessarily asked for an already-supplied date. [Targeted checks](evidence/regression.json) · [Original eight-case review](evidence/eight-case-review.json) |
| Retest the revised prompt | On 2026-12-03, all ten unit and integration tests passed. All eight fresh replies passed both ADK criteria at 1.0. Gemini 3.6 Flash generated the answers and supplied all 16 scores after the 3.8 judge timed out. The day-30 reply accepted the supplied timing, and the missing-date reply asked when the item arrived. [Eight replies and scores](evidence/delivery-timing-review.json) · [ADK evaluation criteria](https://adk.dev/evaluate/criteria/) |
| Verify the updated deployment | The Enterprise registration remained enabled and pointed to the updated runtime. A fresh day-30 question returned eligibility, the original payment method and 5–7 business days after inspection. [Deployed response](evidence/runtime-delivery-timing.json) |
| Continue the conversation in Gemini Enterprise | In the updated workspace, Harbor Goods asked when a defective personalized item arrived. After the customer supplied day 14, it confirmed free replacement eligibility without asking for the date again. [Two-turn workspace exchange](evidence/workspace-delivery-timing.jpg) |
| Move to a model with quota | A review on 2026-12-03 found the 3.6 Flash deployment returning `RESOURCE_EXHAUSTED` on two of four calls. The runtime was updated in place to 3.5 Flash with retry backoff, so the Enterprise registration still points to it. The prompt also stops the agent offering to arrange a replacement from chat. All ten tests passed. In fresh sessions the final deployment answered a cracked-mug refund question (no refund, free replacement inside 14 days) and a pickup-contact question (use the signed-in order page, keep the code out of chat). A third question still returned HTTP 429, so lab capacity remains a limit on live use. [Deployed replies](evidence/runtime-redeploy.json) |
| Rebuild in a second lab | The first lab project ran out of model quota and was then deleted, so on 2026-12-04 the agent was deployed and registered again in a fresh lab project. The console shows the deployment and the enabled registration. In the Gemini Enterprise workspace the agent declined a refund for a cracked personalized mug, explained the free replacement and asked when it arrived, then confirmed eligibility on day 14 without asking again. Direct calls answered the price-match and pickup-contact questions. All ten tests passed. One workspace attempt failed during a burst of HTTP 429 from the model endpoint, so the agent now backs off for up to about a minute. The shipping screenshot above is from the first lab. [Deployment](evidence/deployment.jpg) · [Registration](evidence/registration.jpg) · [Workspace first turn](evidence/workspace-eligibility.jpg) · [Workspace follow-up](evidence/workspace-delivery-timing.jpg) · [Deployed replies from both labs](evidence/runtime-redeploy.json) |
