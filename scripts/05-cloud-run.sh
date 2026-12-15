#!/usr/bin/env bash
set +x
source "$(dirname "$0")/context.sh"
[[ "${SF_DOMAIN:-}" =~ ^[a-z0-9-]+(\.[a-z0-9-]+)*\.my\.salesforce\.com$ ]] || {
  echo "Set SF_DOMAIN to a Salesforce My Domain host." >&2
  exit 1
}
[[ "$MODEL" =~ ^[A-Za-z0-9._-]+$ ]] || exit 1
cd "$(dirname "$0")/../agents/salesforce-agent"
target=(--project="$PROJECT_ID" --region="$REGION")
describe() { gcloud run services describe salesforce-agent "${target[@]}" --format="$1"; }
uv lock --check
vars="GOOGLE_CLOUD_LOCATION=global,GOOGLE_GENAI_USE_VERTEXAI=True,MODEL=$MODEL"
vars+=",SALESFORCE_DOMAIN=$SF_DOMAIN,SALESFORCE_AUTH_PROVIDER_URI=$SALESFORCE_AUTH_PROVIDER_URI"
# Wait for this update. A pre-existing revision can report Ready during a build.
agents-cli deploy "${target[@]}" --no-confirm-project --max-instances 4 --update-env-vars "$vars"
names=$(describe 'value(spec.template.spec.containers[0].env[].name)')
if grep -Eq 'SALESFORCE_CLIENT_(ID|SECRET)' <<<"$names"; then
  gcloud run services update salesforce-agent "${target[@]}" \
    --remove-env-vars=SALESFORCE_CLIENT_ID,SALESFORCE_CLIENT_SECRET
fi
account=$(describe 'value(spec.template.spec.serviceAccountName)')
[[ -n "$account" ]] || { echo "Cloud Run service account not found" >&2; exit 1; }
gcloud alpha agent-identity auth-providers add-iam-policy-binding salesforce-2lo-auth-provider \
  --project="$PROJECT_ID" --location="$REGION" --role=roles/agentidentity.user \
  --member="serviceAccount:$account" --format=none
for role in aiplatform.user logging.logWriter cloudtrace.agent serviceusage.serviceUsageConsumer; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" --role="roles/$role" \
    --member="serviceAccount:$account" --condition=None --format=none
done
describe json | python3 -c '
import json, os, sys
service = json.load(sys.stdin)
status = service["status"]
env = {e["name"]:e.get("value") for e in service["spec"]["template"]["spec"]["containers"][0]["env"]}
if any(k in env for k in ("SALESFORCE_CLIENT_SECRET","SALESFORCE_CLIENT_ID")):
    raise SystemExit("Legacy credentials still configured")
if env.get("SALESFORCE_AUTH_PROVIDER_URI") != os.environ["SALESFORCE_AUTH_PROVIDER_URI"]:
    raise SystemExit("Incorrect provider URI")
if status["latestReadyRevisionName"] != status["latestCreatedRevisionName"]:
    raise SystemExit("New revision is not yet serving")
if not any(t.get("revisionName") == status["latestReadyRevisionName"] and t.get("percent") == 100
           for t in status.get("traffic", [])):
    raise SystemExit("Latest revision does not receive all traffic")
if service["metadata"]["annotations"].get("run.googleapis.com/invoker-iam-disabled") == "true":
    raise SystemExit("Cloud Run invoker IAM checks are disabled")
print(status["url"])
'
