#!/usr/bin/env bash
source "$(dirname "$0")/context.sh"
services=(iam agentidentity aiplatform agentidentitycredentials iamcredentials sts
          run cloudbuild artifactregistry logging cloudtrace)
gcloud services enable "${services[@]/%/.googleapis.com}" --project="$PROJECT_ID"
enabled=$(gcloud services list --enabled --project="$PROJECT_ID" --format='value(config.name)')
for service in "${services[@]}"; do
  grep -Fxq "$service.googleapis.com" <<<"$enabled" || { echo "Missing $service" >&2; exit 1; }
done
printf 'Verified %d enabled services.\n' "${#services[@]}"
gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)'
gcloud projects get-ancestors "$PROJECT_ID" --format=json | jq -r '.[] | select(.type=="organization") | .id'
agents-cli info
