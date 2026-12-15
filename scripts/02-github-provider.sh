#!/usr/bin/env bash
set +x
source "$(dirname "$0")/context.sh"
export CLOUDSDK_CORE_DISABLE_FILE_LOGGING=true
provider=github-mcp-auth-provider
target=(--project="$PROJECT_ID" --location="$REGION")
provider_cli=(gcloud alpha agent-identity auth-providers)
if ! "${provider_cli[@]}" describe "$provider" "${target[@]}" --format='value(name)' >/dev/null 2>&1; then
  read -rsp "GitHub token for the read-only tools: " token
  printf '\n'
  [[ "$token" =~ ^[A-Za-z0-9_]+$ ]] || { echo 'Invalid token format' >&2; exit 2; }
  printf '{"--api-key":"%s"}\n' "$token" |
    "${provider_cli[@]}" create "$provider" "${target[@]}" --flags-file=/dev/stdin --format='value(state)'
  unset token
fi
state=$("${provider_cli[@]}" describe "$provider" "${target[@]}" --format='value(state)')
[[ "$state" == ENABLED ]] || { echo "Provider state is $state" >&2; exit 1; }
echo "Provider enabled: $GITHUB_AUTH_PROVIDER_URI"
