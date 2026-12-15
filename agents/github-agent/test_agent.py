import os
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.update(
    MODEL="gemini-3.5-flash",
    GITHUB_AUTH_PROVIDER_URI="projects/sample/locations/us-central1/authProviders/github",
)
from agent.agent import GITHUB_TOOL_FILTER, bearer_headers, github_mcp_toolset


class GithubTest(unittest.TestCase):
    def test_missing(self):
        self.assertEqual(bearer_headers(None), {})
        self.assertEqual(bearer_headers(SimpleNamespace(http=None)), {})

    def test_tokens(self):
        expected = {"Authorization": "Bearer sample", "X-MCP-Readonly": "true"}
        for http in (
            SimpleNamespace(credentials=SimpleNamespace(token="sample")),
            SimpleNamespace(additional_headers={"X-API-Key": "sample"}),
            SimpleNamespace(additional_headers={"X-GOOG-API-KEY": "sample"}),
        ):
            self.assertEqual(bearer_headers(SimpleNamespace(http=http)), expected)

    def test_tool_and_scheme(self):
        tool = github_mcp_toolset()
        self.assertEqual(tool.get_auth_config().auth_scheme.name, os.environ["GITHUB_AUTH_PROVIDER_URI"])
        self.assertEqual(set(GITHUB_TOOL_FILTER), {"search_repositories", "list_issues", "search_issues"})

    def test_per_request_credential(self):
        with patch("agent.agent.McpToolset") as builder:
            tool = github_mcp_toolset()
            config = tool.get_auth_config.return_value
            config.credential_key = "test-key"
            config.exchanged_auth_credential = None
            make_headers = builder.call_args.kwargs["header_provider"]
            def resolve(key):
                self.assertEqual(key, "test-key")
                return SimpleNamespace(http=SimpleNamespace(credentials=SimpleNamespace(token="sample")))
            self.assertEqual(make_headers(SimpleNamespace(get_credential=resolve))["Authorization"], "Bearer sample")
            self.assertEqual(make_headers(None), {})


if __name__ == "__main__":
    unittest.main()
