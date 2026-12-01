"""Tests for command and alias listings."""

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import wk_core


class CommandListingTests(unittest.TestCase):
    def setUp(self):
        self.commands = {
            "get-scenarios": {
                "path": "/scripts/src/gcp/get_scenarios.py",
                "method": "pym",
                "python": ["python3"],
            },
            "add-connect-entries": {
                "path": "/scripts/src/gcp/add_connect_entries.py",
                "method": "direct",
                "python": ["python3"],
            },
            "validate": {
                "path": "/other/validate.py",
                "method": "direct",
                "python": ["python3"],
            },
        }
        wk_core._process_aliases(
            {"gs": "get-scenarios", "get-scen": "get-scenarios", "g": "gs"},
            self.commands,
        )

    def test_default_listing_groups_aliases_and_sorts_commands(self):
        output = io.StringIO()
        with redirect_stdout(output):
            wk_core.print_commands(self.commands)
        self.assertEqual(
            output.getvalue(),
            "Available commands:\n"
            "  add-connect-entries\n"
            "  get-scenarios (g, get-scen, gs)\n"
            "  validate\n",
        )

    def test_verbose_listing_groups_by_full_directory(self):
        output = io.StringIO()
        with redirect_stdout(output):
            wk_core.print_commands(self.commands, verbose=True)
        other = Path("/other").resolve()
        gcp = Path("/scripts/src/gcp").resolve()
        self.assertEqual(
            output.getvalue(),
            f"Available commands:\n\n{other}:\n"
            "  validate [MISSING]\n"
            f"\n{gcp}:\n"
            "  add-connect-entries [MISSING]\n"
            "  get-scenarios (g, get-scen, gs) [MISSING]\n",
        )

    def test_verbose_listing_marks_missing_script(self):
        output = io.StringIO()
        with redirect_stdout(output):
            wk_core.print_commands({"remote-only": {
                "path": "/not/available/remote_only.py",
                "method": "direct",
                "python": ["python3"],
            }}, verbose=True)
        self.assertIn("remote-only [MISSING]", output.getvalue())

    def test_independent_commands_for_same_script_are_not_aliases(self):
        self.commands["other-mode"] = {
            **self.commands["get-scenarios"],
            "method": "direct",
        }
        output = io.StringIO()
        with redirect_stdout(output):
            wk_core.print_commands(self.commands)
        self.assertIn("\n  other-mode\n", output.getvalue())

    def test_hidden_command_is_omitted_but_visible_alias_remains_listed(self):
        commands = {"ms": dict(self.commands["get-scenarios"])}
        wk_core._process_aliases({"skms": "ms"}, commands)
        wk_core._process_hidden(["ms"], commands)
        output = io.StringIO()
        with redirect_stdout(output):
            wk_core.print_commands(commands)
        self.assertNotIn("\n  ms\n", output.getvalue())
        self.assertIn("\n  skms\n", output.getvalue())

    def test_hidden_commands_load_from_config(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            config = Path(temp_dir) / ".wk_config.toml"
            config.write_text(
                '[explicit.ms]\npath = "/scripts/manage_scenarios.py"\n'
                '[aliases]\nskms = "ms"\n'
                '[hidden]\ncommands = ["ms"]\n',
                encoding="utf-8",
            )
            with patch("wk_core.Path.home", return_value=Path(temp_dir)):
                commands = wk_core.load_config()
        self.assertTrue(commands["ms"]["_hidden"])
        self.assertNotIn("_hidden", commands["skms"])

    def test_all_listing_includes_hidden_commands(self):
        wk_core._process_hidden(["validate"], self.commands)
        output = io.StringIO()
        with redirect_stdout(output):
            wk_core.print_commands(self.commands, show_hidden=True)
        self.assertIn("\n  validate\n", output.getvalue())

    def test_all_flag_lists_hidden_commands(self):
        wk_core._process_hidden(["validate"], self.commands)
        output = io.StringIO()
        with (
            patch("sys.argv", ["wk", "--all"]),
            patch("wk_core.load_config", return_value=self.commands),
            redirect_stdout(output),
            self.assertRaises(SystemExit) as result,
        ):
            wk_core.main()
        self.assertEqual(result.exception.code, 0)
        self.assertIn("\n  validate\n", output.getvalue())

    def test_explicit_rename_groups_discovered_name_and_alias(self):
        commands = {"get-scenarios": dict(self.commands["get-scenarios"])}
        commands["get-scenarios"]["method"] = "direct"
        wk_core._process_explicit(
            {
                "get-scen": {
                    "path": "/scripts/src/gcp/get_scenarios.py",
                    "method": "pym",
                },
            },
            ["python3"],
            commands,
        )
        wk_core._process_aliases({"gs": "get-scen"}, commands)
        output = io.StringIO()
        with redirect_stdout(output):
            wk_core.print_commands(commands)
        self.assertEqual(
            output.getvalue(),
            "Available commands:\n  get-scen (get-scenarios, gs)\n",
        )
        self.assertEqual(commands["get-scenarios"]["method"], "pym")
        self.assertEqual(commands["gs"]["method"], "pym")

    def test_verbose_flags_without_command_show_directories(self):
        for flag in ("-v", "--verbose"):
            with self.subTest(flag=flag):
                output = io.StringIO()
                with (
                    patch("sys.argv", ["wk", flag]),
                    patch("wk_core.load_config", return_value=self.commands),
                    redirect_stdout(output),
                    self.assertRaises(SystemExit) as result,
                ):
                    wk_core.main()
                self.assertEqual(result.exception.code, 0)
                self.assertIn(
                    f"\n{Path('/scripts/src/gcp').resolve()}:\n",
                    output.getvalue(),
                )

    def test_completion_still_lists_every_alias(self):
        output = io.StringIO()
        with (
            patch("wk_core.load_config", return_value=self.commands),
            redirect_stdout(output),
            self.assertRaises(SystemExit) as result,
        ):
            wk_core._handle_autocomplete(["--_complete"])
        self.assertEqual(result.exception.code, 0)
        self.assertEqual(set(output.getvalue().split()), set(self.commands))

    def test_completion_hides_configured_commands_by_default(self):
        wk_core._process_hidden(["validate"], self.commands)
        output = io.StringIO()
        with (
            patch("wk_core.load_config", return_value=self.commands),
            redirect_stdout(output),
            self.assertRaises(SystemExit) as result,
        ):
            wk_core._handle_autocomplete(["--_complete"])
        self.assertEqual(result.exception.code, 0)
        self.assertNotIn("validate", output.getvalue().split())

    def test_completion_can_include_hidden_commands(self):
        wk_core._process_hidden(["validate"], self.commands)
        output = io.StringIO()
        with (
            patch("wk_core.load_config", return_value=self.commands),
            redirect_stdout(output),
            self.assertRaises(SystemExit) as result,
        ):
            wk_core._handle_autocomplete(["--_complete", "--all"])
        self.assertEqual(result.exception.code, 0)
        self.assertIn("validate", output.getvalue().split())

    def test_argcomplete_delegates_to_marked_python_script(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            script = Path(temp_dir) / "complete.py"
            script.write_text(
                "# PYTHON_ARGCOMPLETE_OK\nimport argcomplete\n",
                encoding="utf-8",
            )
            command = {
                "path": str(script),
                "method": "direct",
                "python": ["python3"],
            }
            with (
                patch("wk_core.load_config", return_value={"example": command}),
                patch.dict(
                    "os.environ",
                    {"COMP_LINE": "wk --option", "COMP_POINT": "12"},
                ),
                patch("wk_core.os.fstat"),
                patch("wk_core.subprocess.run") as run,
                self.assertRaises(SystemExit) as result,
            ):
                wk_core._handle_argcomplete(
                    ["--_complete-args", "example", "--option"],
                )

        self.assertEqual(result.exception.code, 0)
        cmd, = run.call_args.args
        self.assertEqual(cmd[1:], [str(script.resolve()), "--option"])
        self.assertEqual(run.call_args.kwargs["pass_fds"], (8,))
        self.assertEqual(run.call_args.kwargs["env"]["_ARGCOMPLETE"], "1")
        self.assertEqual(run.call_args.kwargs["env"]["_ARGCOMPLETE_IFS"], "\013")

    def test_argcomplete_does_not_run_unmarked_or_bash_commands(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            script = Path(temp_dir) / "plain.py"
            script.write_text("print('not a completion script')\n", encoding="utf-8")
            commands = {
                "plain": {
                    "path": str(script),
                    "method": "direct",
                    "python": ["python3"],
                },
                "shell": {
                    "path": str(script),
                    "method": "bash",
                    "python": ["python3"],
                },
            }
            with (
                patch("wk_core.load_config", return_value=commands),
                patch.dict(
                    "os.environ",
                    {"COMP_LINE": "wk ", "COMP_POINT": "3"},
                ),
                patch("wk_core.os.fstat"),
                patch("wk_core.subprocess.run") as run,
            ):
                for key in ("plain", "shell"):
                    with self.subTest(key=key), self.assertRaises(SystemExit):
                        wk_core._handle_argcomplete(["--_complete-args", key])
            run.assert_not_called()

    def test_hidden_command_remains_callable(self):
        wk_core._process_hidden(["validate"], self.commands)
        with (
            patch("sys.argv", ["wk", "validate"]),
            patch("wk_core.load_config", return_value=self.commands),
            patch("wk_core._dispatch_command") as dispatch,
        ):
            wk_core.main()
        dispatch.assert_called_once()


if __name__ == "__main__":
    unittest.main()
