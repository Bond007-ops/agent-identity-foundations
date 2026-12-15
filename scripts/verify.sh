#!/usr/bin/env bash
source "$(dirname "$0")/context.sh"
here=$(cd "$(dirname "$0")" && pwd)
for provider in github-mcp-auth-provider salesforce-2lo-auth-provider; do
  state=$(gcloud alpha agent-identity auth-providers describe "$provider" \
    --project="$PROJECT_ID" --location="$REGION" --format='value(state)')
  [[ "$state" == ENABLED ]] || { echo "Unexpected state: $provider $state" >&2; exit 1; }
done
url=$(bash "$here/03-runtime.sh" --inspect)
agents-cli run --url "$url" --mode a2a --app-name agent "Use search_repositories to find repo:google/adk-python. Cite the public result."
cd "$here/../agents/salesforce-agent"
url=$(gcloud run services describe salesforce-agent --region="$REGION" --project="$PROJECT_ID" --format='value(status.url)')
agents-cli run --url "$url" --mode a2a "${FILE_QUERY:-Search Salesforce Files for a decision about timeouts.}"
