# Agent Identity Foundations

Two Google ADK specialists retrieve a tool credential only when they need it. A GitHub specialist on Agent Runtime uses a federated agent principal. A Salesforce specialist on Cloud Run uses its runtime service account. Each identity gets access to its own provider in Google Cloud Agent Identity Auth Manager.

## Prepare a project

Use Google Cloud Shell with an authorized, billing-enabled development project in an organization. Deployment creates billable cloud resources. You need permission to enable APIs, deploy both workloads, create providers and grant IAM roles. Install the Google Cloud CLI with its alpha commands, Google Agents CLI, Python 3.12, uv and jq.

```bash
cp .env.example .env
# Edit .env and set your own project, region and Salesforce My Domain.
source .env
gcloud config set project "$PROJECT_ID"
bash scripts/01-enable.sh
```

Keep provider credentials out of the project directory. The example contains only non-secret deployment settings.

## Register the GitHub provider

Run `bash scripts/02-github-provider.sh`. The shell reads a GitHub token without echoing it and streams the creation flags to the CLI on standard input. The script verifies the provider state and reuses an existing provider. Use a dedicated credential with the shortest practical lifetime and permissions. The agent needs only repository and issue searches. A classic token with the repo scope also grants write access to private repositories, so a tool allowlist alone cannot limit its underlying privileges.

[Auth provider creation reference](https://docs.cloud.google.com/sdk/gcloud/reference/alpha/agent-identity/auth-providers/create)

## Deploy the GitHub specialist

```bash
export GITHUB_AGENT_URL=$(bash scripts/03-runtime.sh)
agents-cli run --url "$GITHUB_AGENT_URL" --mode a2a --app-name agent \
  "Find the google/adk-python repository and report its name."
```

The deployment first provisions a federated identity and verifies its project, region and engine path. It binds the provider role directly on the GitHub resource. A second request deploys a source archive containing four allowlisted files. The update mask omits identity provisioning. The ADK header callback resolves the current credential at request time. The toolset exposes only repository search, issue search and issue listing.

Run `bash scripts/03-runtime.sh --inspect` to check an existing engine without updating it. Run `python3 -m unittest discover -s tests -v` for packaging and principal checks. The GitHub test module runs from `agents/github-agent` after installing `agent/requirements.txt` in an isolated Python 3.12 environment.

[Google Cloud provider IAM reference](https://docs.cloud.google.com/sdk/gcloud/reference/alpha/agent-identity/auth-providers/add-iam-policy-binding)

## Register the Salesforce provider

Use an app with client credentials enabled, a designated run-as user and access to the intended files. Set `SF_DOMAIN` to its bare My Domain hostname. Run `bash scripts/04-salesforce-provider.sh` and enter the app credentials at the hidden prompts. The script passes these directly to Auth Manager. It builds the token URL from the same hostname the client uses for Salesforce Files, avoiding the need to cache an OAuth response in session state.

## Deploy the Salesforce specialist

Run `bash scripts/05-cloud-run.sh` from the project root with the same configuration loaded. The deployment reads the service account attached to Cloud Run and grants it access on the Salesforce provider. It explicitly removes two legacy fields when migrating an existing service. The application receives only the domain and provider reference for the integration. The ADK injects the OAuth credential into the authenticated function. Its search client restricts requests to a Salesforce My Domain and enriches at most five matching file versions.

For integrated testing, run `FILE_QUERY="Search for a document about timeouts" bash scripts/verify.sh`. Choose a query that you know has a match in your Salesforce org. Inspect both responses for real links and document names. The caller must have permission to invoke each endpoint. Use the approved access route if your organization enforces Identity-Aware Proxy.

Run isolated tests in the Salesforce folder with `uv run --frozen python -m unittest -v test_files`. The optional Terraform directory is a separate deployment scaffold. See [source notes](THIRD_PARTY.md) for attribution and scope.
