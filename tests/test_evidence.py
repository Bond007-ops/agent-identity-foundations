import unittest

from scripts.probe_salesforce import evidence


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        url = "https://example.my.salesforce.com/lightning/r/ContentDocument/001/view"
        self.tool = {"name": "search_salesforce", "response": {"status": "success", "data": [{"url": url}]}}
        self.output = {"text": f"[example]({url})"}
        self.response = {"result": {
            "status": {"state": "completed"},
            "history": [{"parts": [{"data": self.tool}]}],
            "artifacts": [{"parts": [self.output]}],
        }}

    def test_matching_citation(self):
        self.assertEqual(evidence(self.response), (1, 1))

    def test_unmatched_citation(self):
        self.output["text"] = self.output["text"].replace("001", "002")
        with self.assertRaises(ValueError):
            evidence(self.response)

    def test_failed_tool(self):
        self.tool["response"]["status"] = "error"
        with self.assertRaises(ValueError):
            evidence(self.response)
