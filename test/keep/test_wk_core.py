"""Tests for command and alias listings."""

import io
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
            "  validate\n"
            f"\n{gcp}:\n"
            "  add-connect-entries\n"
            "  get-scenarios (g, get-scen, gs)\n",
        )

    def test_independent_commands_for_same_script_are_not_aliases(self):
        self.commands["other-mode"] = {
            **self.commands["get-scenarios"],
            "method": "direct",
        }
        output = io.StringIO()
        with redirect_stdout(output):
            wk_core.print_commands(self.commands)
        self.assertIn("\n  other-mode\n", output.getvalue())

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


if __name__ == "__main__":
    unittest.main()
