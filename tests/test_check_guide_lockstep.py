"""Tests for scripts/check_guide_lockstep.py, run through its command line.

Each test copies the script into a temporary repo layout with its own prompt
list, stub prompts and guide, so no git history or network is needed and
editing the real list never breaks the tests.

    uv run pytest tests/test_check_guide_lockstep.py
"""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check_guide_lockstep.py"
LIST = "# Condensed prompts\nprinciples\njudgement\nui-rules\n"
GUIDE = "src/agents-md/field-guide.md"
ACK = "Field guide: no change needed — wording only, no rule changed"


class CheckGuideLockstep(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        (self.root / "scripts").mkdir()
        shutil.copy(SCRIPT, self.root / "scripts")
        (self.root / "src" / "prompts").mkdir(parents=True)
        (self.root / "src" / "guide-prompts.txt").write_text(LIST)
        for name in ["principles", "judgement", "ui-rules", "ui-loop"]:
            (self.root / "src" / "prompts" / f"{name}.md").write_text(f"{name}\n")
        (self.root / "src" / "agents-md").mkdir()
        (self.root / GUIDE).write_text("guide\n")

    def run_check(self, changed: list[str], body: str = "") -> subprocess.CompletedProcess:
        (self.root / "changed.txt").write_text("".join(f"{p}\n" for p in changed))
        (self.root / "body.txt").write_bytes(body.encode())
        return subprocess.run(
            [sys.executable, "scripts/check_guide_lockstep.py",
             "--changed-files", "changed.txt", "--body-file", "body.txt"],
            cwd=self.root, capture_output=True, text=True,
        )

    def assertFailsNaming(self, result: subprocess.CompletedProcess, *paths: str) -> None:
        self.assertNotEqual(result.returncode, 0, result.stdout)
        for path in paths:
            self.assertIn(path, result.stderr)

    def test_listed_prompt_without_guide_fails_and_names_both(self) -> None:
        result = self.run_check(["src/prompts/principles.md"])
        self.assertFailsNaming(result, "src/prompts/principles.md", GUIDE)
        self.assertIn("Field guide: no change needed — <reason>", result.stderr)

    def test_failure_names_every_changed_listed_prompt(self) -> None:
        result = self.run_check(["src/prompts/principles.md", "src/prompts/ui-rules.md", "README.md"])
        self.assertFailsNaming(result, "src/prompts/principles.md", "src/prompts/ui-rules.md", GUIDE)

    def test_acknowledgement_line_passes(self) -> None:
        result = self.run_check(["src/prompts/principles.md"], f"Tightens one sentence.\n\n{ACK}\n")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_acknowledgement_in_a_crlf_body_passes(self) -> None:
        body = f"## Summary\r\nTightens one sentence.\r\n\r\n{ACK}\r\n## Verify\r\nRead it.\r\n"
        result = self.run_check(["src/prompts/principles.md"], body)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_acknowledgement_without_a_reason_fails(self) -> None:
        result = self.run_check(["src/prompts/principles.md"], "Field guide: no change needed — \n")
        self.assertFailsNaming(result, "src/prompts/principles.md", GUIDE)

    def test_acknowledgement_inside_a_line_does_not_count(self) -> None:
        result = self.run_check(["src/prompts/principles.md"], f"Don't write `{ACK}` here.\n")
        self.assertFailsNaming(result, GUIDE)

    def test_guide_changed_with_listed_prompt_passes(self) -> None:
        result = self.run_check(["src/prompts/principles.md", GUIDE])
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_guide_only_passes(self) -> None:
        result = self.run_check([GUIDE])
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unlisted_prompt_passes(self) -> None:
        result = self.run_check(["src/prompts/ui-loop.md"])
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_overlay_copy_of_a_listed_prompt_passes(self) -> None:
        result = self.run_check(["overlays/someone/prompts/principles.md"])
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_listed_name_with_no_prompt_file_fails(self) -> None:
        (self.root / "src" / "prompts" / "judgement.md").unlink()
        result = self.run_check(["README.md"])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("judgement", result.stderr)
        self.assertIn("src/guide-prompts.txt", result.stderr)


if __name__ == "__main__":
    unittest.main()
