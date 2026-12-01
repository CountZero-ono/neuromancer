#!/usr/bin/env python3
"""Unit tests for Neuromancer status.py."""

import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

# Ensure project root is importable
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import status  # noqa: E402

ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def strip_ansi(text: str) -> str:
    return ANSI_RE.sub("", text)


class TestShortenPath(unittest.TestCase):
    def test_home_prefix_does_not_mangle_sibling_user(self):
        with mock.patch("os.path.expanduser", return_value="/home/fuad"):
            self.assertEqual(status.shorten_path("/home/fuad/proj", 25), "~/proj")
            self.assertEqual(status.shorten_path("/home/fuad", 25), "~")
            self.assertEqual(status.shorten_path("/home/fuad2/proj", 25), "/home/fuad2/proj")

    def test_trailing_slash_preserved_basename(self):
        with mock.patch("os.path.expanduser", return_value="/home/fuad"):
            out = status.shorten_path("/home/fuad/Projects/super-long-project-name/", max_len=15)
            self.assertEqual(out, "...super-long-project-name")


class TestPowerTelemetry(unittest.TestCase):
    def test_ignores_device_scope_peripheral_battery(self):
        with tempfile.TemporaryDirectory() as tmp:
            mouse = os.path.join(tmp, "hidpp_battery_0")
            os.makedirs(mouse)
            with open(os.path.join(mouse, "type"), "w") as f:
                f.write("Battery\n")
            with open(os.path.join(mouse, "scope"), "w") as f:
                f.write("Device\n")
            with open(os.path.join(mouse, "capacity"), "w") as f:
                f.write("75\n")

            self.assertEqual(status.get_power_telemetry(sys_power=tmp), "")

    def test_averages_dual_system_batteries_and_ac_mains(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name, cap in (("BAT0", "60"), ("BAT1", "80")):
                p = os.path.join(tmp, name)
                os.makedirs(p)
                with open(os.path.join(p, "type"), "w") as f:
                    f.write("Battery\n")
                with open(os.path.join(p, "scope"), "w") as f:
                    f.write("System\n")
                with open(os.path.join(p, "capacity"), "w") as f:
                    f.write(f"{cap}\n")

            ac = os.path.join(tmp, "AC")
            os.makedirs(ac)
            with open(os.path.join(ac, "type"), "w") as f:
                f.write("Mains\n")
            with open(os.path.join(ac, "online"), "w") as f:
                f.write("1\n")

            out = strip_ansi(status.get_power_telemetry(sys_power=tmp))
            self.assertIn("AC (70%)", out)

    def test_low_battery_on_discharging(self):
        with tempfile.TemporaryDirectory() as tmp:
            bat = os.path.join(tmp, "BAT0")
            os.makedirs(bat)
            with open(os.path.join(bat, "type"), "w") as f:
                f.write("Battery\n")
            with open(os.path.join(bat, "capacity"), "w") as f:
                f.write("12\n")

            out = status.get_power_telemetry(sys_power=tmp)
            self.assertIn(status.RED_ALERT, out)
            self.assertIn("12%", strip_ansi(out))


class TestGitInfo(unittest.TestCase):
    def test_preserves_branch_when_git_status_times_out(self):
        def fake_run(cmd, **kwargs):
            if "rev-parse" in cmd:
                return subprocess.CompletedProcess(cmd, 0, stdout="/tmp/repo\nmain\n", stderr="")
            if "status" in cmd:
                raise subprocess.TimeoutExpired(cmd, 0.6)
            raise AssertionError(f"Unexpected cmd: {cmd}")

        with mock.patch("os.path.exists", return_value=True), mock.patch("subprocess.run", side_effect=fake_run):
            branch, dirty = status.get_git_info("/tmp/repo")
            self.assertEqual(branch, "main")
            self.assertFalse(dirty)


class TestContextAndQuotas(unittest.TestCase):
    def test_context_fallback_uses_percentage_not_cumulative_input_after_compaction(self):
        payload = {
            "terminal_width": 130,
            "model": {"display_name": "Gemini 4 Neon"},
            "context_window": {
                "remaining_percentage": 90,
                "context_window_size": 1_000_000,
                "total_input_tokens": 1_800_000,
                "total_output_tokens": 250_000,
            },
        }
        out = strip_ansi(status.render_deck(payload))
        self.assertIn("CTX", out)
        self.assertIn("10%", out)
        self.assertIn("100k / 1M", out)

    def test_context_derives_percentage_when_remaining_percentage_missing(self):
        payload = {
            "terminal_width": 130,
            "model": {"display_name": "Gemini 4 Neon"},
            "context_window": {
                "used_tokens": 400_000,
                "context_window_size": 1_000_000,
            },
        }
        out = strip_ansi(status.render_deck(payload))
        self.assertIn("40%", out)
        self.assertIn("400k / 1M", out)

    def test_current_usage_dict_extracts_live_tokens_not_zero(self):
        payload = {
            "terminal_width": 130,
            "model": {"display_name": "Gemini 4 Neon"},
            "context_window": {
                "remaining_percentage": 86,
                "context_window_size": 1_000_000,
                "total_input_tokens": 137_400,
                "total_output_tokens": 59_500,
                "current_usage": {
                    "input_tokens": 37_400,
                    "cache_read_input_tokens": 100_000,
                    "output_tokens": 2_000,
                },
            },
        }
        out = strip_ansi(status.render_deck(payload))
        self.assertIn("137.4k / 1M", out)
        self.assertNotIn("0 / 1M", out)

    def test_current_usage_empty_dict_or_na_falls_back_cleanly(self):
        payload = {
            "terminal_width": 130,
            "model": {"display_name": "Gemini 4 Neon"},
            "context_window": {
                "remaining_percentage": "N/A",
                "context_window_size": 1_000_000,
                "total_input_tokens": 137_400,
                "total_output_tokens": 59_500,
                "current_usage": {},
            },
        }
        out = strip_ansi(status.render_deck(payload))
        self.assertIn("14%", out)
        self.assertIn("137.4k / 1M", out)
        self.assertNotIn("0 / 1M", out)
        self.assertNotIn("CACHE", out)

    def test_ctx_percentage_syncs_with_live_current_usage_and_lights_min_block(self):
        payload = {
            "terminal_width": 160,
            "model": {"display_name": "Gemini 4 Neon (Medium)"},
            "context_window": {
                "remaining_percentage": 96,
                "context_window_size": 1_000_000,
                "total_input_tokens": 38_500,
                "total_output_tokens": 1_100,
                "current_usage": {
                    "input_tokens": 28_600,
                    "cache_read_input_tokens": 0,
                },
            },
        }
        raw = status.render_deck(payload)
        out = strip_ansi(raw)
        self.assertIn("[CTX ▰▱▱▱▱▱▱▱ 3%] 28.6k / 1M", out)
        self.assertIn("[CACHE ▱▱▱▱▱ 0%]", out)
        self.assertIn("[IO ↑38.5k ↓1.1k]", out)
        self.assertNotIn("(↑38.5k", out)
        self.assertIn(status.RED_ALERT, raw)

        payload["terminal_width"] = 110
        out_narrow = strip_ansi(status.render_deck(payload))
        self.assertNotIn("[IO ", out_narrow)

    def test_cache_hit_gauge_wide_and_compact_and_gemini_key_alias(self):
        payload = {
            "terminal_width": 150,
            "model": {"display_name": "Gemini 4 Neon"},
            "context_window": {
                "context_window_size": 1_000_000,
                "current_usage": {
                    "input_tokens": 18_000,
                    "cache_read_tokens": 82_000,
                },
            },
        }
        out_wide = strip_ansi(status.render_deck(payload))
        self.assertIn("100k / 1M", out_wide)
        self.assertIn("[CACHE ▰▰▰▰▱ 82%]", out_wide)

        payload["terminal_width"] = 120
        out_compact = strip_ansi(status.render_deck(payload))
        self.assertIn("[CACHE 82%]", out_compact)
        self.assertNotIn("[CACHE ▰▰▰▰▱ 82%]", out_compact)

    def test_claude_code_payload_workspace_session_and_cost(self):
        payload = {
            "terminal_width": 130,
            "session_id": "cc88a12b-9901",
            "model": {"id": "claude-opus-4-1", "display_name": "Opus 4.1"},
            "workspace": {
                "current_dir": "/tmp/claude-demo/sub",
                "project_dir": "/tmp/claude-demo",
            },
            "cost": {"total_cost_usd": 0.42},
            "context_window": {
                "total_input_tokens": 25_000,
                "total_output_tokens": 4_500,
                "context_window_size": 200_000,
                "used_percentage": 18,
                "current_usage": {
                    "input_tokens": 12_000,
                    "cache_read_input_tokens": 24_000,
                },
            },
        }
        out = strip_ansi(status.render_deck(payload))
        self.assertIn("Opus 4.1", out)
        self.assertIn("claude-demo", out)
        self.assertIn("cc88a12b", out)
        self.assertIn("36k / 200k", out)
        self.assertIn("COST $0.42", out)

    def test_3p_claude_bucket_preferred_over_gemini_fallback(self):
        payload = {
            "terminal_width": 130,
            "model": {"display_name": "Claude Opus 4"},
            "quota": {
                "gemini-5h": {"remaining_fraction": 0.99, "reset_in_seconds": 3600},
                "claude-5h": {"remaining_fraction": 0.42, "reset_in_seconds": 7200},
                "claude-weekly": {"remaining_fraction": 0.77, "reset_in_seconds": 86400},
            },
        }
        out = strip_ansi(status.render_deck(payload))
        self.assertIn("3P 5H", out)
        self.assertIn("42%", out)
        self.assertIn("3P 7D", out)
        self.assertIn("77%", out)

    def test_argon_null_fraction_does_not_block_valid_bucket(self):
        payload = {
            "terminal_width": 130,
            "model": {"display_name": "Gemini 4 Argon"},
            "quota": {
                "argon-weekly": {"remaining_fraction": None},
                "gemini-weekly": {"remaining_fraction": 0.65, "reset_in_seconds": 86400},
            },
        }
        out = strip_ansi(status.render_deck(payload))
        self.assertIn("7D", out)
        self.assertIn("65%", out)

    def test_malformed_and_null_fields_never_crash(self):
        payload = {
            "terminal_width": "N/A",
            "agent_state": None,
            "model": None,
            "cwd": None,
            "vcs": "broken",
            "context_window": {"remaining_percentage": "N/A", "used_tokens": "bad"},
            "quota": {"gemini-5h": {"remaining_fraction": "N/A", "reset_in_seconds": None}},
            "subagents": "not-a-list",
            "sandbox": "not-a-dict",
        }
        out = strip_ansi(status.render_deck(payload))
        self.assertIn("DECK:", out)
        self.assertIn("CTX", out)

    def test_narrow_terminal_uses_three_lines_and_skips_sys_and_pwr(self):
        payload = {
            "terminal_width": 85,
            "model": {"display_name": "Gemini 4 Neon"},
            "quota": {"gemini-5h": {"remaining_fraction": 0.8}},
        }
        with mock.patch.object(status, "get_system_telemetry") as mock_sys, mock.patch.object(
            status, "get_power_telemetry"
        ) as mock_pwr:
            out = strip_ansi(status.render_deck(payload))
            self.assertEqual(len(out.splitlines()), 3)
            mock_sys.assert_not_called()
            mock_pwr.assert_not_called()


class TestMainStreamingDecoder(unittest.TestCase):
    def test_multiple_json_objects_uses_last_valid_dict(self):
        stream = (
            json.dumps({"model": {"display_name": "OldModel"}, "terminal_width": 120})
            + "\n  \n"
            + json.dumps({"model": {"display_name": "LatestModel"}, "terminal_width": 120})
        )
        fake_stdin = io.StringIO(stream)
        fake_stdin.isatty = lambda: False
        fake_stdout = io.StringIO()

        with mock.patch.object(sys, "stdin", fake_stdin), mock.patch.object(sys, "stdout", fake_stdout):
            status.main()

        out = strip_ansi(fake_stdout.getvalue())
        self.assertIn("LatestModel", out)
        self.assertNotIn("OldModel", out)


if __name__ == "__main__":
    unittest.main()
