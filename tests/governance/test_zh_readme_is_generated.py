"""README.zh-CN.md's status region must be generated, so it cannot drift silently (issue #204)."""

import unittest
from pathlib import Path

from tools.governance import common, gen_views, yamlmini

ROOT = Path(__file__).resolve().parents[2]


class ZhReadmeIsGeneratedTest(unittest.TestCase):
    def test_zh_readme_status_region_is_a_generated_view_target(self):
        paths = [target.path for target in gen_views.default_targets()]
        self.assertIn(
            "README.zh-CN.md",
            paths,
            "README.zh-CN.md is not a generated view target; its status table is hand-maintained",
        )
        state_bytes = (ROOT / "PROJECT_STATE.yaml").read_bytes()
        state = yamlmini.loads(state_bytes.decode("utf-8"), path="PROJECT_STATE.yaml")
        source_sha = common.sha256_bytes(state_bytes)
        target = next(t for t in gen_views.default_targets() if t.path == "README.zh-CN.md")
        status, detail = gen_views.inspect_target(
            target, ROOT, target.payload_fn(state), source_sha
        )
        self.assertEqual(status, "ok", "README.zh-CN.md status region is %s: %s" % (status, detail))
