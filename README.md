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
