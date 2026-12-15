import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import requests

os.environ.update(
    MODEL="gemini-3.5-flash",
    SALESFORCE_DOMAIN="training.my.salesforce.com",
    SALESFORCE_AUTH_PROVIDER_URI="projects/sample/locations/us-central1/authProviders/salesforce",
)
from app.salesforce_client import SalesforceClient, _build_sosl
from app.tools import _extract_token, build_search_salesforce
from app.agent import salesforce_client, root_agent


class FileTests(unittest.TestCase):
    def test_no_static_app_credential_or_auth_method(self):
        self.assertEqual(root_agent.name, "salesforce_agent")
        self.assertFalse(hasattr(salesforce_client, "authenticate"))
        self.assertEqual(set(vars(salesforce_client)), {"api_version", "instance_url", "domain"})

    def test_domain(self):
        client = SalesforceClient("https://training.my.salesforce.com/")
        self.assertEqual(client.instance_url, "https://training.my.salesforce.com")
        for host in ("example.com", "training.my.salesforce.com/path", "https://invalid.example"):
            with self.assertRaises(ValueError):
                SalesforceClient(host)

    def test_token_adapters(self):
        for cred in (
            SimpleNamespace(oauth2=SimpleNamespace(access_token="example")),
            SimpleNamespace(http=SimpleNamespace(credentials=SimpleNamespace(token="example"))),
            SimpleNamespace(http=SimpleNamespace(additional_headers={"Authorization": "Bearer example"})),
        ):
            self.assertEqual(_extract_token(cred), "example")
        self.assertIsNone(_extract_token(None))

    def test_injection_and_no_token_in_result(self):
        search = Mock()
        search.search_files.return_value = [{"name": "decision.md"}]
        wrapped = build_search_salesforce(search)
        retrieved = SimpleNamespace(oauth2=SimpleNamespace(access_token="test-value"))
        self.assertEqual(wrapped.func("timeout", None)["status"], "error")
        search.search_files.assert_not_called()
        response = wrapped.func("timeout", retrieved)
        self.assertNotIn("test-value", str(response))
        search.search_files.assert_called_once_with("test-value", "timeout")
        self.assertEqual(response["data"], [{"name": "decision.md"}])

    def test_provider_error_is_generic(self):
        client = Mock()
        client.search_files.side_effect = requests.HTTPError("private upstream details")
        wrapped = build_search_salesforce(client)
        result = wrapped.func("timeout", SimpleNamespace(oauth2=SimpleNamespace(access_token="sample")))
        self.assertEqual(result["status"], "error")
        self.assertNotIn("private upstream", str(result))

    def test_latest_documents_only(self):
        clause = _build_sosl("ADR-007")
        self.assertIn("IsLatest = true", clause)
        self.assertIn(r"ADR\-007", clause)

    @patch("app.salesforce_client.requests.get")
    def test_enrichment_is_bounded_and_fault_tolerant(self, get):
        get.return_value.is_redirect = False
        get.return_value.json.return_value = {
            "searchRecords": [
                {"Id": str(i), "ContentDocumentId": "file" + str(i), "Title": "Decision", "FileExtension": "txt"}
                for i in range(7)
            ]
        }
        with patch.object(salesforce_client, "download_version_text",
                          side_effect=[ValueError("unsupported"), "sample", "a", "b", "c"]) as fetch:
            docs = salesforce_client.search_files("example", "timeout")
            self.assertEqual(len(docs), 7)
            self.assertEqual(fetch.call_count, 5)
            self.assertEqual(docs[0]["snippet"], "")
            self.assertEqual(docs[1]["snippet"], "sample")
            self.assertEqual(docs[-1]["snippet"], "")
            self.assertTrue(docs[0]["url"].endswith("/file0/view"))


if __name__ == "__main__":
    unittest.main()
