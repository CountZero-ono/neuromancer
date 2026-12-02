#!/usr/bin/env python3
"""
Generate reproducible, 2x retina terminal screenshots for Neuromancer's README
using real output from status.py rendered via headless Chromium + Pillow.
"""

import html
import json
import os
import re
import subprocess
import sys
import tempfile
from unittest import mock
from PIL import Image

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(ROOT_DIR, "assets")
STATUS_PY = os.path.join(ROOT_DIR, "status.py")

if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import status  # noqa: E402

# Standard xterm 256-color palette generator
def _build_xterm_256() -> list[str]:
    base16 = [
        "#000000", "#800000", "#008000", "#808000",
        "#000080", "#800080", "#008080", "#c0c0c0",
        "#808080", "#ff0000", "#00ff00", "#ffff00",
        "#0000ff", "#ff00ff", "#00ffff", "#ffffff",
    ]
    cube = [0, 95, 135, 175, 215, 255]
    colors = list(base16)
    for r in cube:
        for g in cube:
            for b in cube:
                colors.append(f"#{r:02x}{g:02x}{b:02x}")
    for i in range(24):
        v = 8 + i * 10
        colors.append(f"#{v:02x}{v:02x}{v:02x}")
    return colors


XTERM_256 = _build_xterm_256()
ANSI_TOKEN_RE = re.compile(r"\x1b\[([0-9;]*)m")


def ansi_to_html(text: str) -> str:
    """Converts ANSI SGR escape sequences (0, 1, 2, 38;5;N) to inline HTML spans."""
    out = []
    fg = None
    bold = False
    dim = False
    pos = 0

    def emit(chunk: str):
        if not chunk:
            return
        escaped = html.escape(chunk)
        styles = []
        if fg:
            styles.append(f"color:{fg}")
        if bold:
            styles.append("font-weight:700")
        if dim:
            styles.append("opacity:0.62")
        if styles:
            out.append(f'<span style="{";".join(styles)}">{escaped}</span>')
        else:
            out.append(escaped)

    for m in ANSI_TOKEN_RE.finditer(text):
        emit(text[pos : m.start()])
        pos = m.end()
        codes = [int(c) for c in m.group(1).split(";") if c.isdigit()] or [0]
        i = 0
        while i < len(codes):
            c = codes[i]
            if c == 0:
                fg = None
                bold = False
                dim = False
            elif c == 1:
                bold = True
            elif c == 2:
                dim = True
            elif c == 38 and i + 2 < len(codes) and codes[i + 1] == 5:
                idx = codes[i + 2]
                if 0 <= idx < len(XTERM_256):
                    fg = XTERM_256[idx]
                i += 2
            i += 1

    emit(text[pos:])
    return "".join(out)


def build_html(title: str, body_html: str, min_width: int) -> str:
    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    background: #08090c;
    padding: 20px;
    display: inline-block;
  }}
  .window {{
    width: max-content;
    min-width: {min_width}px;
    background: #0e1017;
    border: 1px solid #262b38;
    border-radius: 12px;
    box-shadow: 0 18px 42px rgba(0, 0, 0, 0.55);
    overflow: hidden;
  }}
  .titlebar {{
    height: 34px;
    background: #141720;
    border-bottom: 1px solid #222735;
    display: flex;
    align-items: center;
    padding: 0 14px;
    position: relative;
  }}
  .dots {{
    display: flex;
    gap: 7px;
  }}
  .dot {{
    width: 11px;
    height: 11px;
    border-radius: 50%;
  }}
  .dot.red {{ background: #ff5f56; }}
  .dot.yellow {{ background: #ffbd2e; }}
  .dot.green {{ background: #27c93f; }}
  .title {{
    position: absolute;
    left: 50%;
    transform: translateX(-50%);
    font-family: "Fira Sans", "DejaVu Sans", sans-serif;
    font-size: 12px;
    color: #7b849b;
    letter-spacing: 0.02em;
    white-space: nowrap;
  }}
  .terminal {{
    padding: 18px 24px 20px 22px;
    font-family: "FiraCode Nerd Font", "CaskaydiaCove Nerd Font", "Noto Color Emoji", monospace;
    font-size: 14px;
    line-height: 1.62;
    color: #d8dee9;
    white-space: pre;
    font-variant-ligatures: none;
  }}
  .theme-label {{
    font-family: "FiraCode Nerd Font", monospace;
    font-size: 11.5px;
    color: #6b7388;
    margin-top: 12px;
    margin-bottom: 4px;
  }}
  .theme-label:first-child {{
    margin-top: 0;
  }}
  .divider {{
    height: 1px;
    background: #1c202c;
    margin: 12px 0;
  }}
</style>
</head>
<body>
  <div class="window">
    <div class="titlebar">
      <div class="dots">
        <span class="dot red"></span>
        <span class="dot yellow"></span>
        <span class="dot green"></span>
      </div>
      <div class="title">{html.escape(title)}</div>
    </div>
    <div class="terminal">{body_html}</div>
  </div>
</body>
</html>
"""


def render_png(title: str, body_html: str, out_path: str, min_width: int = 700, viewport_w: int = 1900, viewport_h: int = 500):
    html_doc = build_html(title, body_html, min_width)
    with tempfile.TemporaryDirectory() as tmp:
        html_path = os.path.join(tmp, "shot.html")
        raw_png = os.path.join(tmp, "raw.png")
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(html_doc)

        cmd = [
            "chromium",
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            "--force-device-scale-factor=2",
            f"--window-size={viewport_w},{viewport_h}",
            f"--screenshot={raw_png}",
            f"file://{html_path}",
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        img = Image.open(raw_png).convert("RGB")
        bg = (8, 9, 12)  # #08090c
        pixels = img.load()
        w, h = img.size

        # Find bounding box of non-background pixels
        min_x, min_y, max_x, max_y = w, h, 0, 0
        for y in range(h):
            for x in range(w):
                if pixels[x, y] != bg:
                    if x < min_x:
                        min_x = x
                    if y < min_y:
                        min_y = y
                    if x > max_x:
                        max_x = x
                    if y > max_y:
                        max_y = y

        pad = 24  # 12px at 2x scale
        crop_box = (
            max(0, min_x - pad),
            max(0, min_y - pad),
            min(w, max_x + pad + 1),
            min(h, max_y + pad + 1),
        )
        cropped = img.crop(crop_box)
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        cropped.save(out_path, optimize=True)
        print(f"Saved {out_path} ({cropped.size[0]}x{cropped.size[1]})")


def run_status_subprocess(payload: dict, icons: str) -> str:
    env = os.environ.copy()
    env["NEUROMANCER_ICONS"] = icons
    res = subprocess.run(
        [sys.executable, STATUS_PY],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        env=env,
        check=True,
    )
    return res.stdout.rstrip("\n")


def main():
    # 1. Standard wide 2-line session (assets/preview.png)
    p1 = {
        "terminal_width": 160,
        "agent_state": "ready" if False else "idle",
        "model": {"display_name": "Gemini 4 Neon"},
        "project_name": "neuromancer",
        "vcs": {"branch": "main", "dirty": True},
        "cwd": "~/Projects/neuromancer",
        "conversation_id": "9f0f1df9-87b7-4064",
        "context_window": {
            "remaining_percentage": 82,
            "context_window_size": 1_000_000,
            "current_usage": {
                "input_tokens": 24_000,
                "cache_read_input_tokens": 148_000,
                "cache_creation_input_tokens": 8_000,
            },
            "total_input_tokens": 420_000,
            "total_output_tokens": 18_600,
        },
        "quota": {
            "gemini-5h": {"remaining_fraction": 0.85, "reset_in_seconds": 5400},
            "gemini-weekly": {"remaining_fraction": 0.62, "reset_in_seconds": 259200},
        },
        "task_count": 2,
        "subagents": ["reviewer"],
        "artifact_count": 3,
    }
    with mock.patch.object(status, "get_system_telemetry", return_value=("39%", "0.56")), mock.patch.object(
        status, "get_power_telemetry", return_value=f"{status.GREEN_PHOSPHOR}{status.ICON_PWR_AC} (94%){status.RESET}"
    ):
        out1 = status.render_deck(p1)
    render_png(
        "antigravity-cli — neuromancer",
        ansi_to_html(out1),
        os.path.join(ASSETS_DIR, "preview.png"),
        min_width=1200,
        viewport_w=2300,
        viewport_h=240,
    )

    # 2. Orchestrator mode with Argon quota & warm context (assets/02-orchestrator.png)
    p2 = {
        "terminal_width": 140,
        "agent_state": "thinking",
        "model": {"display_name": "Orchestrator", "id": "orchestrator"},
        "orchestrator": {
            "planner": "Gemini 4 Argon",
            "executor": "Claude Sonnet 4.5",
        },
        "project_name": "flatline-mk2",
        "vcs": {"branch": "feat/graph-sync", "dirty": False},
        "cwd": "~/Projects/flatline-mk2",
        "conversation_id": "c41a8e20-112b",
        "context_window": {
            "remaining_percentage": 32,
            "context_window_size": 1_000_000,
            "current_usage": {
                "input_tokens": 210_000,
                "cache_read_input_tokens": 410_000,
                "cache_creation_input_tokens": 60_000,
            },
            "total_input_tokens": 1_240_000,
            "total_output_tokens": 41_000,
        },
        "quota": {
            "argon-5h": {"remaining_fraction": 0.44, "reset_in_seconds": 8100},
            "argon-weekly": {"remaining_fraction": 0.72, "reset_in_seconds": 367200},
        },
    }
    with mock.patch.object(status, "get_system_telemetry", return_value=("46%", "1.12")), mock.patch.object(
        status, "get_power_telemetry", return_value=""
    ):
        out2 = status.render_deck(p2)
    render_png(
        "antigravity-cli — orchestrator mode",
        ansi_to_html(out2),
        os.path.join(ASSETS_DIR, "02-orchestrator.png"),
        min_width=1100,
        viewport_w=2300,
        viewport_h=240,
    )

    # 3. Narrow terminal split (< 100 cols) with 3-line fold & critical alert (assets/03-narrow.png)
    p3 = {
        "terminal_width": 88,
        "agent_state": "tool_use",
        "model": {"display_name": "Gemini 4 Neon"},
        "project_name": "neuromancer",
        "vcs": {"branch": "main", "dirty": True},
        "cwd": "~/Projects/neuromancer",
        "context_window": {
            "remaining_percentage": 14,
            "context_window_size": 512_000,
            "current_usage": {
                "input_tokens": 310_000,
                "cache_read_input_tokens": 66_000,
                "cache_creation_input_tokens": 64_000,
            },
            "total_input_tokens": 690_000,
            "total_output_tokens": 28_000,
        },
        "quota": {
            "gemini-5h": {"remaining_fraction": 0.18, "reset_in_seconds": 2700},
            "gemini-weekly": {"remaining_fraction": 0.54, "reset_in_seconds": 194400},
        },
    }
    out3 = status.render_deck(p3)
    render_png(
        "antigravity-cli — narrow split (88 cols)",
        ansi_to_html(out3),
        os.path.join(ASSETS_DIR, "03-narrow.png"),
        min_width=760,
        viewport_w=1200,
        viewport_h=280,
    )

    # 4. Icon themes side by side (assets/04-themes.png)
    p4 = {
        "terminal_width": 125,
        "agent_state": "working",
        "model": {"display_name": "Gemini 4 Neon"},
        "project_name": "neuromancer",
        "vcs": {"branch": "main", "dirty": False},
        "cwd": "~/Projects/neuromancer",
        "conversation_id": "9f0f1df9-87b7",
        "context_window": {
            "remaining_percentage": 76,
            "context_window_size": 1_000_000,
            "current_usage": {
                "input_tokens": 36_000,
                "cache_read_input_tokens": 192_000,
                "cache_creation_input_tokens": 12_000,
            },
            "total_input_tokens": 510_000,
            "total_output_tokens": 15_000,
        },
        "quota": {
            "gemini-5h": {"remaining_fraction": 0.91, "reset_in_seconds": 10800},
            "gemini-weekly": {"remaining_fraction": 0.74, "reset_in_seconds": 345600},
        },
    }
    theme_blocks = []
    for i, theme in enumerate(("unicode", "nerd", "ascii")):
        rendered = run_status_subprocess(p4, theme)
        label = f'<div class="theme-label">NEUROMANCER_ICONS="{theme}"</div>'
        sep = '<div class="divider"></div>' if i > 0 else ""
        theme_blocks.append(f"{sep}{label}{ansi_to_html(rendered)}")

    render_png(
        "neuromancer — icon themes (unicode · nerd · ascii)",
        "".join(theme_blocks),
        os.path.join(ASSETS_DIR, "04-themes.png"),
        min_width=1000,
        viewport_w=2100,
        viewport_h=480,
    )


if __name__ == "__main__":
    main()
