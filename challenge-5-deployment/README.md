# Challenge 5 · Harbor Goods customer support

The agent answers questions using the fictional Harbor Goods [FAQ](app/policy.md). It runs as an ADK app on Agent Runtime and is designed for native ADK registration with Gemini Enterprise. The runtime is regional (`us-central1`), and the Gemini model uses the global endpoint.

## Verify locally

The [eight-case dataset](evals/policies.evalset.json) was generated with Gemini for Challenge 4. This challenge reruns the two cases affected by the deployment prompt. Both passed semantic accuracy and customer safety. The fee reply leaves undocumented fees and timelines unspecified. The defective-item reply asks for the delivery date. [Observed replies and scores](evidence/regression.json)

With the temporary lab project selected and Application Default Credentials configured, run from this directory:

```sh
uv sync --frozen --extra eval
export GOOGLE_CLOUD_PROJECT="$(gcloud config get-value project)"
export GOOGLE_CLOUD_LOCATION=global GOOGLE_GENAI_USE_ENTERPRISE=true
uv run pytest tests/unit tests/integration
uv run adk eval app evals/policies.evalset.json:fee,missing --config_file_path evals/config.json
```

## Deploy and register

```sh
agents-cli deploy --region us-central1 --no-confirm-project --update-env-vars GOOGLE_CLOUD_LOCATION=global
agents-cli publish gemini-enterprise --list
agents-cli publish gemini-enterprise --registration-type adk \
  --gemini-enterprise-app-id "$GEMINI_ENTERPRISE_APP_ID" \
  --display-name "Harbor Goods Support" \
  --description "Answers Harbor Goods returns, replacement, and order verification questions."
```

Set `GEMINI_ENTERPRISE_APP_ID` to the full resource name of the workshop app. The deployment CLI records the runtime resource in local deployment metadata. [ADK deployment guide](https://adk.dev/deploy/agent-runtime/) · [Create a Gemini Enterprise app](https://docs.cloud.google.com/gemini/enterprise/docs/create-app) · [Register an ADK agent](https://docs.cloud.google.com/gemini/enterprise/docs/register-and-manage-an-adk-agent)

## Workshop verification · 2026-12-03

| Challenge requirement | Evidence |
| --- | --- |
| Deploy the agent to Agent Platform | Agent Runtime reported deployment success in `us-central1`. A direct ADK request to the deployed runtime returned an answer. [Cloud Console deployment](evidence/deployment.jpg) |
| Create a Gemini Enterprise app and register the agent | Harbor Goods Workshop was created in the global location with the lab trial. Its agents table shows Harbor Goods Support as an enabled Agent Engine registration. [Cloud Console registration](evidence/registration.jpg) |
| Invoke the agent through Gemini Enterprise | The signed-in student selected Harbor Goods Support from the organization's agents and submitted two questions. It explained the 14-day replacement window and requested the delivery date, then confirmed that expedited fees and timing were unspecified. [Eligibility exchange](evidence/workspace-eligibility.jpg) · [Shipping exchange](evidence/workspace-shipping.jpg) |
| Verify agent behavior before submission | Eight unit and integration tests passed. Both targeted ADK cases passed both configured metrics. [ADK evaluation results](evidence/regression.json) |
