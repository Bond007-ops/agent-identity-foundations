"""Deploy source separately from Agent Identity provisioning. Requires the gcloud CLI."""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

SOURCE = Path(__file__).resolve().parents[1] / "agents/github-agent"
FILES = ("Dockerfile", "agent/agent.py", "agent/main.py", "agent/requirements.txt")
ROLES = ("aiplatform.user", "serviceusage.serviceUsageConsumer", "browser",
         "cloudapiregistry.viewer", "logging.logWriter", "monitoring.metricWriter",
         "cloudtrace.agent")
DISPLAY = "github-agent-v2"


def cli(*arguments):
    return subprocess.check_output(["gcloud", *arguments], text=True).strip()


def archive(root=SOURCE):
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as tar:
        for name in FILES:
            path = root / name
            if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
                raise ValueError(f"Unexpected source path: {name}")
            tar.add(path, arcname=name)
    return base64.b64encode(data.getvalue()).decode()


def package(provider, model, region):
    env = {
        "GOOGLE_CLOUD_LOCATION": "global",
        "GOOGLE_GENAI_USE_VERTEXAI": "True",
        "GOOGLE_CLOUD_AGENT_ENGINE_LOCATION": region,
        "MODEL": model,
        "GITHUB_MCP_URL": "https://api.githubcopilot.com/mcp/",
        "GITHUB_AUTH_PROVIDER_URI": provider,
    }
    spec = {
        "agentFramework": "google-adk",
        "sourceCodeSpec": {"inlineSource": {"sourceArchive": archive()}, "imageSpec": {}},
        "deploymentSpec": {
            "env": [{"name": key, "value": value} for key, value in env.items()],
            "minInstances": 1, "maxInstances": 4, "containerConcurrency": 8,
            "resourceLimits": {"cpu": "1", "memory": "4Gi"},
        },
    }
    mask = ["displayName", "spec.agentFramework", "spec.sourceCodeSpec.inlineSource.sourceArchive",
            "spec.sourceCodeSpec.imageSpec", *("spec.deploymentSpec." + k for k in spec["deploymentSpec"])]
    return {"displayName": DISPLAY, "spec": spec}, ",".join(mask)


def principal(engine, parent):
    name = engine["name"]
    value = engine["spec"]["effectiveIdentity"].removeprefix("principal://")
    if not re.fullmatch(re.escape(parent) + r"/[0-9]+", name):
        raise ValueError("Engine does not belong to this project and region")
    if not re.fullmatch(r"agents\.global\.org-\d+\.system\.id\.goog/resources/aiplatform/" + re.escape(name), value):
        raise ValueError("Expected a resource-specific Agent Identity principal")
    return "principal://" + value


class Runtime:
    def __init__(self, project, region):
        self.project, self.region = project, region
        number = cli("projects", "describe", project, "--format=value(projectNumber)")
        self.parent = f"projects/{number}/locations/{region}/reasoningEngines"
        self.base = f"https://{region}-aiplatform.googleapis.com/v1beta1/"

    def request(self, path, body=None, method="GET"):
        auth = cli("auth", "print-access-token")
        req = Request(self.base + path, method=method, headers={
            "Authorization": "Bearer " + auth, "Content-Type": "application/json"
        }, data=None if body is None else json.dumps(body).encode())
        try:
            with urlopen(req, timeout=90) as response:
                return json.load(response)
        except HTTPError as err:
            raise RuntimeError(f"{method} failed with HTTP {err.code}. Check the operation in Vertex AI.") from err

    def wait(self, operation):
        deadline = time.monotonic() + 1800
        while not operation.get("done"):
            if time.monotonic() >= deadline:
                raise TimeoutError("Check the existing operation before retrying")
            time.sleep(12)
            operation = self.request(operation["name"])
        if "error" in operation:
            raise RuntimeError(operation["error"].get("message", "Operation failed"))
        return operation.get("response", {})

    def find(self):
        from urllib.parse import urlencode
        matches, page = [], self.parent
        while page:
            listing = self.request(page)
            matches.extend(x for x in listing.get("reasoningEngines", []) if x.get("displayName") == DISPLAY)
            token = listing.get("nextPageToken")
            page = self.parent + "?" + urlencode({"pageToken": token}) if token else None
        if len(matches) > 1:
            raise ValueError("Several engines have this display name. Resolve the duplicate first.")
        return self.request(matches[0]["name"]) if matches else None

    def deploy(self, provider, model):
        existing = self.find()
        if existing is None:
            create = {"displayName": DISPLAY, "spec": {"identityType": "AGENT_IDENTITY"}}
            existing = self.wait(self.request(self.parent, create, "POST"))
        subject = principal(existing, self.parent)
        for role in ROLES:
            cli("projects", "add-iam-policy-binding", self.project, f"--member={subject}",
                f"--role=roles/{role}", "--condition=None", "--quiet", "--format=none")
        cli("alpha", "agent-identity", "auth-providers", "add-iam-policy-binding",
            "github-mcp-auth-provider", "--location=" + self.region, "--project=" + self.project,
            "--role=roles/agentidentity.user", "--member=" + subject, "--format=none")
        body, mask = package(provider, model, self.region)
        self.wait(self.request(existing["name"] + "?updateMask=" + mask, body, "PATCH"))
        return self.request(existing["name"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inspect", action="store_true", help="Read an existing engine without making changes")
    args = parser.parse_args()
    runtime = Runtime(os.environ["PROJECT_ID"], os.environ["REGION"])
    provider = os.environ["GITHUB_AUTH_PROVIDER_URI"]
    result = runtime.find() if args.inspect else runtime.deploy(provider, os.environ["MODEL"])
    if not result:
        raise SystemExit("Engine not found")
    principal(result, runtime.parent)
    env = {v["name"]: v.get("value") for v in result["spec"].get("deploymentSpec", {}).get("env", [])}
    if env.get("GITHUB_AUTH_PROVIDER_URI") != provider or any(k in env for k in ("GITHUB_TOKEN", "GITHUB_PERSONAL_ACCESS_TOKEN")):
        raise SystemExit("The live environment does not match the intended provider configuration")
    print(runtime.base.replace("/v1beta1/", "/v1/") + result["name"])
