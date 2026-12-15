"""Validate A2A tool evidence in memory. No prompts, links or responses are logged."""
import json
import os
import re
import subprocess
import uuid
from urllib.request import Request, urlopen


def evidence(envelope):
    task = envelope.get("result", {})
    if task.get("status", {}).get("state") != "completed":
        raise ValueError("The A2A task did not complete")
    rows = [
        row
        for turn in task.get("history", [])
        for part in turn.get("parts", [])
        for tool in [part.get("data", {})]
        if tool.get("name") == "search_salesforce"
        for response in [tool.get("response", {})]
        if response.get("status") == "success"
        for row in response.get("data", [])
    ]
    documents = {row["url"] for row in rows if "/ContentDocument/" in row.get("url", "")}
    answer = " ".join(
        part.get("text", "") for item in task.get("artifacts", []) for part in item.get("parts", [])
    )
    cited = set(re.findall(r"https://[^\s/]+/lightning/r/ContentDocument/[A-Za-z0-9]+/view", answer))
    if not cited or not cited.issubset(documents):
        raise ValueError("Expected citations backed by successful Salesforce tool responses")
    return len(documents), len(cited)


def gcloud(*args):
    return subprocess.check_output(["gcloud", *args], text=True).strip()


def main():
    base = gcloud("run", "services", "describe", "salesforce-agent",
                  "--region=" + os.environ["REGION"], "--project=" + os.environ["PROJECT_ID"],
                  "--format=value(status.url)")
    if not re.fullmatch(r"https://[a-z0-9.-]+\.run\.app", base):
        raise ValueError("Expected a Cloud Run endpoint")
    headers = {"Authorization": "Bearer " + gcloud("auth", "print-identity-token"),
               "Content-Type": "application/json"}
    rpc = base + "/a2a/app"
    with urlopen(Request(rpc + "/.well-known/agent-card.json", headers=headers), timeout=30) as response:
        if json.load(response).get("name") != "salesforce_agent":
            raise ValueError("Unexpected A2A agent")
    payload = {
        "jsonrpc": "2.0", "id": str(uuid.uuid4()), "method": "message/send",
        "params": {
            "message": {"role": "user", "kind": "message", "messageId": str(uuid.uuid4()),
                        "parts": [{"kind": "text", "text": os.environ["FILE_QUERY"]}]},
            "configuration": {"blocking": True},
        },
    }
    request = Request(rpc, headers=headers, data=json.dumps(payload).encode())
    with urlopen(request, timeout=180) as response:
        found, cited = evidence(json.load(response))
    print(f"Verified {cited} citations across {found} matching files.")


if __name__ == "__main__":
    main()
