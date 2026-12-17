import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"deploy"))
# Backend-only Docker build doesn't include deploy/. CI tests this file separately.
try:
    from validate_manifest import validate
except ModuleNotFoundError:
    validate=None

@unittest.skipIf(validate is None,"Release validation script is tested separately in CI checkout.")
class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.repo="Example/BranchMerge"
        self.run={"id":123,"event":"push","conclusion":"success","path":".github/workflows/release.yml",
                  "head_repository":{"full_name":self.repo},"head_sha":"a"*40}
        prefix="ghcr.io/example/branchmerge"
        self.manifest={"version":"v1.0.0-rc.1","commit":"a"*40,"run_id":"123",
                       "backend":prefix+"-backend@sha256:"+"b"*64,"web":prefix+"-web@sha256:"+"c"*64}

    def test_valid_digests(self):
        self.assertEqual(validate(self.manifest,self.run,self.repo,123)["backend"],self.manifest["backend"])

    def test_untrusted_or_failed_runs(self):
        for change in ({"event":"pull_request"},{"conclusion":"failure"},{"path":".github/workflows/ci.yml"},
                       {"head_repository":{"full_name":"someone/else"}},{"head_sha":"b"*40}):
            with self.subTest(change=change),self.assertRaises(ValueError):
                validate(self.manifest,{**self.run,**change},self.repo,123)

    def test_reject_tag_or_wrong_repo(self):
        for change in ({"backend":"ghcr.io/example/branchmerge-backend:latest"},
                       {"web":"ghcr.io/other/branchmerge-web@sha256:"+"c"*64},
                       {"web":"ghcr.io/example/branchmerge-web@sha256:bad"},{"version":"unsafe;command"},{"run_id":"124"}):
            with self.subTest(change=change),self.assertRaises(ValueError):
                validate({**self.manifest,**change},self.run,self.repo,123)
