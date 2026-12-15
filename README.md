# Agent Identity Foundations

Two Google ADK specialists retrieve a tool credential only when they need it. A GitHub specialist on Agent Runtime uses a federated agent principal. A Salesforce specialist on Cloud Run uses its runtime service account. Each identity gets access to its own provider in Google Cloud Agent Identity Auth Manager.

## What happens on a request

```mermaid
flowchart LR
    C[Authenticated A2A caller] --> G[GitHub agent on Agent Runtime]
    C --> S[Salesforce agent on Cloud Run]
    G -->|Federated principal| GP[GitHub provider]
    S -->|Service account| SP[Salesforce OAuth provider]
    GP -->|Per-call header| M[GitHub MCP]
    SP -->|Injected credential| F[Salesforce Files]
    G --> V[Gemini on Vertex AI]
    S --> V
```

The two workloads expose Agent2Agent interfaces for a Gemini Enterprise workflow. The GitHub toolset receives a read-only header and exposes three search and listing operations. The Salesforce tool receives a short-lived OAuth credential through ADK, selects the latest file versions and returns bounded excerpts and source links. Neither specialist needs the other provider.

The most consequential migration issue was a successful deployment that retained old client settings. Cloud Run merged the environment update with the previous revision. The deployment script now removes both legacy fields and checks the provider URI, invocation policy setting, latest ready revision and traffic allocation.

## Verification from an isolated deployment

| Check | Observed result |
|---|---|
| Identity and access | Both providers enabled. Each workload had a provider-specific user grant. A temporary operator also held diagnostic access. |
| GitHub | The deployed agent's issue count and a public repository lookup matched GitHub API responses. |
| Salesforce | A timeout search found eight distinct files. All three links in the answer matched successful tool responses, including the relevant architecture decision record. |
| Cloud Run | The latest revision received 100% of traffic. Both former client settings were absent, invoker IAM checks were on and the service had no public role binding. |
| Automated checks | Six packaging and citation checks, four GitHub adapter tests and seven Salesforce client and tool tests passed. |
| Independent assessment | Five of five configuration checkpoints passed, for 100/100. |

The run used an ephemeral project, the supplied provisioning flow and real integrations. The reusable scripts express that deployment as separate steps. The runtime inspector and citation checker were exercised against live resources or their responses. A fresh deployment using only these scripts and the optional Terraform scaffold were outside this verification. No persistent demo endpoint is provided.

## Reproduce the workflow

### 1. Prepare a project

Use Google Cloud Shell with an authorized, billing-enabled development project in an organization. Deployment creates billable cloud resources. You need permission to enable APIs, deploy both workloads, create providers and grant IAM roles. Install the Google Cloud CLI with its alpha commands, Google Agents CLI, Python 3.12, uv and jq.

```bash
cp .env.example .env
# Edit .env and set your own project, region and Salesforce My Domain.
source .env
gcloud config set project "$PROJECT_ID"
bash scripts/01-enable.sh
```

Keep provider credentials out of the project directory. The example contains only non-secret deployment settings.

### 2. Register the GitHub provider

Run `bash scripts/02-github-provider.sh`. The shell reads a GitHub token without echoing it and streams the creation flags to the CLI on standard input. The script verifies the provider state and reuses an existing provider. Use a dedicated credential with the shortest practical lifetime and permissions. The agent needs only repository and issue searches. A classic token with the repo scope also grants write access to private repositories, so a tool allowlist alone cannot limit its underlying privileges.

[Auth provider creation reference](https://docs.cloud.google.com/sdk/gcloud/reference/alpha/agent-identity/auth-providers/create)

### 3. Deploy the GitHub specialist

```bash
export GITHUB_AGENT_URL=$(bash scripts/03-runtime.sh)
agents-cli run --url "$GITHUB_AGENT_URL" --mode a2a --app-name agent \
  "Find the google/adk-python repository and report its name."
```

The deployment first provisions a federated identity and verifies its project, region and engine path. It binds the provider role directly on the GitHub resource. A second request deploys a source archive containing four allowlisted files. The update mask omits identity provisioning. The ADK header callback resolves the current credential at request time. The toolset exposes only repository search, issue search and issue listing.

Run `bash scripts/03-runtime.sh --inspect` to check an existing engine without updating it. Run `python3 -m unittest discover -s tests -v` for packaging and principal checks. The GitHub test module runs from `agents/github-agent` after installing `agent/requirements.txt` in an isolated Python 3.12 environment.

[Google Cloud provider IAM reference](https://docs.cloud.google.com/sdk/gcloud/reference/alpha/agent-identity/auth-providers/add-iam-policy-binding)

### 4. Register the Salesforce provider

Use an app with client credentials enabled, a designated run-as user and access to the intended files. Set `SF_DOMAIN` to its bare My Domain hostname. Run `bash scripts/04-salesforce-provider.sh` and enter the app credentials at the hidden prompts. The script passes these directly to Auth Manager. It builds the token URL from the same hostname the client uses for Salesforce Files, avoiding the need to cache an OAuth response in session state.

### 5. Deploy the Salesforce specialist

Run `bash scripts/05-cloud-run.sh` from the project root with the same configuration loaded. The deployment reads the service account attached to Cloud Run and grants it access on the Salesforce provider. It explicitly removes two legacy fields when migrating an existing service. The application receives only the domain and provider reference for the integration. The ADK injects the OAuth credential into the authenticated function. Its search client restricts requests to a Salesforce My Domain and enriches at most five matching file versions.

For integrated testing, run `FILE_QUERY="Search for a document about timeouts" bash scripts/verify.sh`. Choose a query that you know has a match in your Salesforce org. Inspect both responses for real links and document names. The caller must have permission to invoke each endpoint. Use the approved access route if your organization enforces Identity-Aware Proxy.

Run isolated tests in the Salesforce folder with `uv run --frozen python -m unittest -v test_files`. The optional Terraform directory is a separate deployment scaffold. See [source notes](THIRD_PARTY.md) for attribution and scope.

## Check the evidence

Use a CLI login with Cloud Run invocation rights that can mint an identity token. A Cloud Shell SSH session may support access tokens only. In that case, use a separately authorized CLI login for the same development account. Keep IAM enforcement enabled.

```bash
python3 -m unittest discover -s tests -v
export FILE_QUERY="Search Salesforce for a timeout decision and return its document link."
python3 scripts/probe_salesforce.py
```

[The probe](scripts/probe_salesforce.py) checks the A2A agent card, submits a blocking request and matches every Salesforce document citation to the successful tool results. It prints only counts. This verifies document provenance. A reviewer should still check how accurately the answer interprets the source.

## Retiring a deployment

Revoke the dedicated test credential after use. In a shared project, remove only this deployment's resources and IAM bindings. Account for the runtime engine, Cloud Run service, providers, build artifacts and any optional storage. Keep source documents and raw conversation traces out of Git.
