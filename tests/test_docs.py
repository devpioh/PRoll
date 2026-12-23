import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class DocsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        src = Path(__file__).resolve().parents[1]
        (self.root / "scripts").mkdir()
        shutil.copy(src / "scripts/doc-manager.py", self.root / "scripts/doc-manager.py")
        for p in (src / "docs").rglob("_template.md"):
            dest = self.root / p.relative_to(src)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(p, dest)
        self.plans = self.root / "docs/work-plans"
        for name in ("planned", "works", "done", "deprecated"):
            (self.plans / name).mkdir()
        (self.root / "docs/ai-rules").mkdir()
        (self.root / "docs/ai-rules/doc-gen-issue.md").write_text(
            ''.join(f'- {k}: 0\n' for k in 'plan spec note tech review'.split()), encoding='utf8')
        self.cli("reindex")

    def cli(self, *args, fail=False):
        r = subprocess.run([sys.executable, "scripts/doc-manager.py", *args], cwd=self.root,
                           capture_output=True, encoding="utf8", env=dict(os.environ, PYTHONUTF8="1"))
        self.assertEqual(bool(r.returncode), fail, r.stderr)
        return r.stdout

    def test_session(self):
        self.cli("create", "plan", "inventory", "--title", "인벤토리")
        self.cli("status", "plan-0001", "working")
        self.cli("create", "plan", "storage", "--parent", "plan-0001")
        self.cli("status", "plan-0002", "working")
        p = next(self.plans.glob("works/*storage.md"))
        p.write_text(p.read_text(encoding="utf8").replace("다음 행동:", "다음 행동: 호환성 확인") +
                     "\n상세 이력 테스트\n", encoding="utf8")
        self.cli("validate", fail=True)
        self.cli("reindex")
        self.assertIn("호환성 확인", (self.plans/"plan-index.md").read_text(encoding="utf8"))
        self.assertNotIn("상세 이력 테스트", self.cli("summary", "plan-0002"))
        self.cli("status", "plan-0002", "paused")
        self.cli("status", "plan-0002", "done")
        self.assertIn("상세 이력 테스트", self.cli("show", "plan-0002"))
        self.assertIn("plan-0002", self.cli("children", "plan-0001"))
        self.assertIn("plan-0001", self.cli("list", "--status", "working"))
        self.assertNotIn("plan-0002", self.cli("list"))
        self.assertIn("storage", self.cli("search", "호환성"))
        self.cli("validate")

    def test_kinds_and_number(self):
        for kind in ("spec", "review", "note", "tech", "plan"):
            self.cli("create", kind, "sample")
        self.cli("validate")
        next(self.root.glob("docs/work-note/note-*.md")).unlink()
        self.assertIn("note-0002", self.cli("create", "note", "again"))
        self.cli("status", "plan-0001", "deprecated")
        self.cli("validate")

    def test_invalid(self):
        self.cli("create", "plan", "../unsafe", fail=True)
        self.cli("create", "plan", "a", "--parent", "plan-0011", fail=True)
        self.cli("create", "plan", "a")
        p = next(self.plans.glob("planned/*@a.md"))
        s = p.read_text(encoding="utf8")
        uid = s.split("uid: ")[1].splitlines()[0]
        p.write_text(s.replace("uid: ", f"parent: {uid}\nuid: "), encoding="utf8")
        self.cli("validate", fail=True)
        p.write_text(s, encoding="utf8")
        shutil.copy(p, p.with_name("plan-0001@b.md"))
        self.cli("validate", fail=True)
        self.cli("status", "plan-0001", "done", fail=True)


if __name__ == "__main__":
    unittest.main()
