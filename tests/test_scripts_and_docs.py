import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "scripts"
EXPECTED_SCRIPTS = [
    "setup-sandbox.sh",
    "install-cs2.sh",
    "start-server.sh",
    "connection-info.sh",
]


def run_script(script_name: str, args: list[str], env_overrides: dict[str, str] | None = None):
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": os.environ.get("HOME", ""),
    }
    if env_overrides:
        env.update(env_overrides)
    return subprocess.run(
        ["/bin/bash", str(SCRIPTS_DIR / script_name), *args],
        cwd=REPO_ROOT,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


class ScriptsCliTests(unittest.TestCase):
    def test_all_scripts_exist_and_are_executable(self):
        for name in EXPECTED_SCRIPTS:
            path = SCRIPTS_DIR / name
            self.assertTrue(path.is_file(), f"Missing script: {path}")
            self.assertTrue(os.access(path, os.X_OK), f"Script is not executable: {path}")

    def test_all_shell_files_pass_syntax_check_in_system_bash(self):
        shell_files = sorted(SCRIPTS_DIR.rglob("*.sh"))
        self.assertGreaterEqual(len(shell_files), len(EXPECTED_SCRIPTS))
        for path in shell_files:
            result = subprocess.run(
                ["/bin/bash", "-n", str(path)],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, msg=f"{path}: {result.stderr}")

    def test_help_flag_works_for_every_script(self):
        for name in EXPECTED_SCRIPTS:
            result = run_script(name, ["--help"])
            self.assertEqual(result.returncode, 0, msg=f"{name}: {result.stderr}")
            self.assertIn("--team", result.stdout)
            self.assertIn("--project", result.stdout)

    def test_missing_required_team_or_project_fails_clearly(self):
        for name in EXPECTED_SCRIPTS:
            no_team = run_script(name, ["--project", "demo-proj"])
            self.assertNotEqual(no_team.returncode, 0, msg=name)
            self.assertIn("--team", no_team.stderr)

            no_project = run_script(name, ["--team", "demo-team"])
            self.assertNotEqual(no_project.returncode, 0, msg=name)
            self.assertIn("--project", no_project.stderr)

    def test_unknown_flag_fails_clearly(self):
        for name in EXPECTED_SCRIPTS:
            result = run_script(name, ["--definitely-not-a-flag"])
            self.assertNotEqual(result.returncode, 0, msg=name)
            self.assertIn("--definitely-not-a-flag", result.stderr)

    def test_setup_sandbox_validates_numeric_vcpus(self):
        result = run_script(
            "setup-sandbox.sh",
            ["--team", "demo-team", "--project", "demo-proj", "--vcpus", "two"],
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--vcpus", result.stderr)

    def test_start_server_requires_valid_token_file_without_leaking_contents(self):
        missing_flag = run_script(
            "start-server.sh",
            ["--team", "demo-team", "--project", "demo-proj"],
        )
        self.assertNotEqual(missing_flag.returncode, 0)
        self.assertIn("--token-file", missing_flag.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            bad_token_file = Path(tmp) / "token.txt"
            secret_sentinel = "NOT_A_HEX_TOKEN_SECRET_VALUE_999"
            bad_token_file.write_text(secret_sentinel + "\n", encoding="utf-8")

            bad_result = run_script(
                "start-server.sh",
                [
                    "--team",
                    "demo-team",
                    "--project",
                    "demo-proj",
                    "--token-file",
                    str(bad_token_file),
                ],
            )
            self.assertNotEqual(bad_result.returncode, 0)
            self.assertIn("32-character hexadecimal", bad_result.stderr)
            self.assertNotIn(secret_sentinel, bad_result.stderr)
            self.assertNotIn(secret_sentinel, bad_result.stdout)

    def test_start_server_validates_map_and_mode_arguments(self):
        with tempfile.TemporaryDirectory() as tmp:
            token_file = Path(tmp) / "token.txt"
            token_file.write_text("0123456789abcdef0123456789abcdef\n", encoding="utf-8")

            bad_map = run_script(
                "start-server.sh",
                [
                    "--team",
                    "demo-team",
                    "--project",
                    "demo-proj",
                    "--token-file",
                    str(token_file),
                    "--map",
                    "de_dust2;rm",
                ],
            )
            self.assertNotEqual(bad_map.returncode, 0)
            self.assertIn("--map", bad_map.stderr)

            bad_mode = run_script(
                "start-server.sh",
                [
                    "--team",
                    "demo-team",
                    "--project",
                    "demo-proj",
                    "--token-file",
                    str(token_file),
                    "--game-mode",
                    "competitive",
                ],
            )
            self.assertNotEqual(bad_mode.returncode, 0)
            self.assertIn("--game-mode", bad_mode.stderr)

    def test_common_read_steam_token_handles_crlf(self):
        common_sh = SCRIPTS_DIR / "lib" / "common.sh"
        self.assertTrue(common_sh.is_file(), "Missing scripts/lib/common.sh")
        with tempfile.TemporaryDirectory() as tmp:
            token_file = Path(tmp) / "token.txt"
            token = "0123456789abcdefABCDEF0123456789"
            token_file.write_bytes((token + "\r\nsecond-line-ignored\r\n").encode("ascii"))
            result = subprocess.run(
                [
                    "/bin/bash",
                    "-c",
                    'source "$1"; read_steam_token "$2"',
                    "_",
                    str(common_sh),
                    str(token_file),
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            self.assertEqual(result.stdout.strip(), token)


class DocumentationTests(unittest.TestCase):
    def test_required_docs_exist_and_handoff_is_removed(self):
        for rel in ["README.md", "QUICK_START.md", "scripts/README.md"]:
            path = REPO_ROOT / rel
            self.assertTrue(path.is_file(), f"Missing {rel}")
            self.assertGreater(len(path.read_text(encoding="utf-8").strip()), 50)
        self.assertFalse((REPO_ROOT / "docs" / "handoff.md").exists())

    def test_all_local_markdown_links_and_anchors_resolve(self):
        md_files = sorted(REPO_ROOT.rglob("*.md"))
        self.assertGreaterEqual(len(md_files), 6)
        link_re = re.compile(r"\]\((?!https?://|mailto:)([^)#]+)?(?:#([^)]+))?\)")
        for path in md_files:
            text = path.read_text(encoding="utf-8")
            for target_rel, anchor in link_re.findall(text):
                target = (path.parent / target_rel).resolve() if target_rel else path
                self.assertTrue(
                    target.exists(),
                    f"Broken link in {path.relative_to(REPO_ROOT)}: {target_rel}",
                )
                if anchor and target.is_file():
                    target_text = target.read_text(encoding="utf-8")
                    headings = [
                        re.sub(r"[^\w -]", "", h.lower()).strip().replace(" ", "-")
                        for h in re.findall(r"^#+\s+(.+)$", target_text, re.M)
                    ]
                    self.assertIn(
                        anchor,
                        headings,
                        f"Broken anchor #{anchor} in {path.relative_to(REPO_ROOT)} -> {target.relative_to(REPO_ROOT)}",
                    )

    def test_no_personal_handoff_identifiers_remain(self):
        forbidden = [
            "jacks-projects-886b90d6",
            "192.168.1.219",
            "alpha\\scubbo",
            "sbx_czoQhwYjwCM1ckT39RJhvMspHZln",
            "cmd_50f844cf97bb4343a162e20c22e0",
        ]
        for path in list(REPO_ROOT.rglob("*.md")) + list(SCRIPTS_DIR.rglob("*")):
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for item in forbidden:
                self.assertNotIn(
                    item,
                    text,
                    f"Personal identifier {item!r} found in {path.relative_to(REPO_ROOT)}",
                )


if __name__ == "__main__":
    unittest.main()
