import base64
import io
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import runtime


class PackagingTests(unittest.TestCase):
    def test_archive_allows_only_reviewed_source(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in (*runtime.FILES, ".env", "agent/credentials.json", "agent/.env"):
                target = root / name
                target.parent.mkdir(exist_ok=True, parents=True)
                target.write_text("fixture")
            data = base64.b64decode(runtime.archive(root))
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as bundle:
                self.assertEqual(set(bundle.getnames()), set(runtime.FILES))
            (root / "Dockerfile").unlink()
            (root / "Dockerfile").symlink_to(root / ".env")
            with self.assertRaises(ValueError):
                runtime.archive(root)

    def test_code_update_does_not_reprovision_identity_or_forward_parent_variables(self):
        with patch.dict("os.environ", {"OTHER_SETTING": "sentinel"}):
            body, mask = runtime.package("example-provider", "model", "us-central1")
        self.assertNotIn("identityType", mask)
        self.assertNotIn("identityType", body["spec"])
        env = {p["name"]: p["value"] for p in body["spec"]["deploymentSpec"]["env"]}
        self.assertEqual(env["GITHUB_AUTH_PROVIDER_URI"], "example-provider")
        self.assertNotIn("OTHER_SETTING", env)
        self.assertNotIn("GOOGLE_CLOUD_PROJECT", env)

    def test_principal_must_reference_the_exact_engine(self):
        parent = "projects/123/locations/us-central1/reasoningEngines"
        name = parent + "/45"
        identity = "agents.global.org-987.system.id.goog/resources/aiplatform/" + name
        engine = {"name": name, "spec": {"effectiveIdentity": identity}}
        self.assertEqual(runtime.principal(engine, parent), "principal://" + identity)
        engine["name"] = parent + "/46"
        with self.assertRaises(ValueError):
            runtime.principal(engine, parent)


if __name__ == "__main__":
    unittest.main()
