#!/usr/bin/env bash
set +x
source "$(dirname "$0")/context.sh"
export CLOUDSDK_CORE_DISABLE_FILE_LOGGING=true
provider=salesforce-2lo-auth-provider
target=(--project="$PROJECT_ID" --location="$REGION")
provider_cli=(gcloud alpha agent-identity auth-providers)
if ! "${provider_cli[@]}" describe "$provider" "${target[@]}" --format='value(name)' >/dev/null 2>&1; then
  python3 - <<'PY' | "${provider_cli[@]}" create "$provider" "${target[@]}" --flags-file=/dev/stdin --format='value(state)'
import getpass
import json
import os
import re
domain = os.environ["SF_DOMAIN"].lower()
if not re.fullmatch(r"[a-z0-9-]+(?:[.][a-z0-9-]+)*[.]my[.]salesforce[.]com", domain):
    raise SystemExit("Set SF_DOMAIN to the bare My Domain host first")
key = getpass.getpass("Salesforce consumer key: ")
secret = getpass.getpass("Salesforce consumer secret: ")
if not key or not secret:
    raise SystemExit("Both values are required")
print(json.dumps({
    "--two-legged-oauth-client-id": key,
    "--two-legged-oauth-client-secret": secret,
    "--two-legged-oauth-token-url": f"https://{domain}/services/oauth2/token",
}))
PY
fi
state=$("${provider_cli[@]}" describe "$provider" "${target[@]}" --format='value(state)')
[[ "$state" == ENABLED ]] || { echo "Provider state is $state" >&2; exit 1; }
echo "Provider enabled: $SALESFORCE_AUTH_PROVIDER_URI"
