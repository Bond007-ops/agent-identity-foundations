#!/usr/bin/env bash
set -euo pipefail
: "${PROJECT_ID:?Set PROJECT_ID}"
: "${REGION:?Set REGION}"
[[ "$PROJECT_ID" =~ ^[a-z][a-z0-9-]{4,28}[a-z0-9]$ ]] || { echo "Set a valid project ID" >&2; exit 2; }
[[ "$REGION" =~ ^[a-z]+-[a-z]+[0-9]+$ ]] || { echo "Set a region" >&2; exit 2; }
ACCOUNT=$(gcloud auth list --filter=status:ACTIVE --format='value(account)')
[[ -n "$ACCOUNT" && $(gcloud config get project 2>/dev/null) == "$PROJECT_ID" ]] || {
  echo "Sign in and select the intended project first." >&2
  exit 2
}
export LOCATION="$REGION" GOOGLE_CLOUD_PROJECT="$PROJECT_ID"
export MODEL="${MODEL:-gemini-3.5-flash}"
BASE="projects/$PROJECT_ID/locations/$REGION/authProviders"
export GITHUB_AUTH_PROVIDER_URI="$BASE/github-mcp-auth-provider"
export SALESFORCE_AUTH_PROVIDER_URI="$BASE/salesforce-2lo-auth-provider"
