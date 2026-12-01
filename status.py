#!/usr/bin/env python3
"""
Neuromancer — Cyberpunk Telemetry Deck & Statusline for Antigravity CLI
Onyx & Cyberpunk Amber Telemetry HUD with Fail-Safe Execution, Dual Quota Timers, and Power Diagnostics
"""

import sys
import json
import os
import re
import subprocess

# ─── Gibson / Neuromancer Cyberpunk Palette ────────────────────────────────────
FRAME_COLOR = "\033[38;5;240m"     # Dark Slate Gray for brackets/lines
BRACKET_COLOR = "\033[38;5;244m"   # Crisp Dim Slate for [ ]
RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"

# Cyberpunk Accent Colors
CYAN = "\033[38;5;39m"             # Matrix Cyan (Model, Git Branch)
AMBER_BRIGHT = "\033[38;5;214m"     # Bright Cyber Amber (State, Quota > 50%)
AMBER_WARM = "\033[38;5;208m"       # Warm Amber-Orange (Quota 20-50%)
RED_ALERT = "\033[38;5;196m"        # Crimson Red (Dirty Git, High Ctx, Low Quota)
GREEN_PHOSPHOR = "\033[38;5;48m"   # Phosphor Green (Ready, Clean Git)
MAGENTA_NEON = "\033[38;5;135m"     # Neon Purple (Tool Use)
WHITE_BRIGHT = "\033[38;5;255m\033[1m"
SHADOW_GRAY = "\033[38;5;238m"     # Dark Shadow for empty gauge blocks

# ─── Icon Presets & Configuration ──────────────────────────────────────────────
# Themes: 'unicode' (Default, zero font dependencies), 'nerd', 'ascii'
ICON_THEMES = {
    "unicode": {
        "READY": "●",
        "THINKING": "◆",
        "WORKING": "⚙",
        "TOOL": "🔧",
        "UNKNOWN": "⏳",
        "VCS": "⎇",
        "MODEL": "⚡",
        "CONV": "💬",
        "DIR": "📁",
        "RESET": "⌛",
        "PROJ": "📦",
        "PWR_AC": "⚡ AC",
        "PWR_BAT": "🔋",
        "PWR_LOW": "🪫",
    },
    "nerd": {
        "READY": "●",
        "THINKING": "◆",
        "WORKING": "⚙",
        "TOOL": "🔧",
        "UNKNOWN": "⏳",
        "VCS": "",
        "MODEL": "⚡",
        "CONV": "󰍪",
        "DIR": "",
        "RESET": "⌛",
        "PROJ": "📦",
        "PWR_AC": "⚡ AC",
        "PWR_BAT": "🔋",
        "PWR_LOW": "🪫",
    },
    "ascii": {
        "READY": "*",
        "THINKING": "~",
        "WORKING": "#",
        "TOOL": "+",
        "UNKNOWN": "?",
        "VCS": "git:",
        "MODEL": "@",
        "CONV": "id:",
        "DIR": "»",
        "RESET": "reset:",
        "PROJ": "pkg:",
        "PWR_AC": "AC",
        "PWR_BAT": "BAT",
        "PWR_LOW": "LOW",
    },
}


def _resolve_icon_theme() -> dict:
    theme_name = os.environ.get("NEUROMANCER_ICONS", "").strip().lower()
    if theme_name not in ICON_THEMES:
        config_path = os.path.expanduser("~/.config/neuromancer/config.json")
        if os.path.exists(config_path):
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                    if isinstance(cfg, dict):
                        cfg_theme = str(cfg.get("icons") or "").strip().lower()
                        if cfg_theme in ICON_THEMES:
                            theme_name = cfg_theme
            except (OSError, json.JSONDecodeError, TypeError, ValueError):
                pass
    if theme_name not in ICON_THEMES:
        theme_name = "unicode"
    return ICON_THEMES[theme_name]


_ICONS = _resolve_icon_theme()

ICON_READY = _ICONS["READY"]
ICON_THINKING = _ICONS["THINKING"]
ICON_WORKING = _ICONS["WORKING"]
ICON_TOOL = _ICONS["TOOL"]
ICON_UNKNOWN = _ICONS["UNKNOWN"]
ICON_VCS = _ICONS["VCS"]
ICON_MODEL = _ICONS["MODEL"]
ICON_CONV = _ICONS["CONV"]
ICON_DIR = _ICONS["DIR"]
ICON_RESET = _ICONS["RESET"]
ICON_PROJ = _ICONS["PROJ"]
ICON_PWR_AC = _ICONS["PWR_AC"]
ICON_PWR_BAT = _ICONS["PWR_BAT"]
ICON_PWR_LOW = _ICONS["PWR_LOW"]

def safe_int(val, default: int = 0) -> int:
    try:
        if val is None:
            return default
        return int(val)
    except (ValueError, TypeError):
        return default


def safe_float(val, default: float = 0.0) -> float:
    try:
        if val is None:
            return default
        return float(val)
    except (ValueError, TypeError):
        return default


def format_tokens(n: int) -> str:
    try:
        n = safe_int(n, 0)
        if n >= 1_000_000:
            val = n / 1_000_000
            return f"{val:.1f}".rstrip('0').rstrip('.') + "M"
        if n >= 1_000:
            val = n / 1_000
            return f"{val:.1f}".rstrip('0').rstrip('.') + "k"
        return str(n)
    except Exception:
        return "0"


def format_reset_time(sec: float) -> str:
    try:
        sec = safe_int(sec, 0)
        if sec <= 0:
            return ""
        days = sec // 86400
        rem = sec % 86400
        hours = rem // 3600
        rem %= 3600
        mins = rem // 60

        if days > 0:
            return f"{days}d {hours}h" if hours > 0 else f"{days}d"
        if hours > 0:
            return f"{hours}h {mins}m" if mins > 0 else f"{hours}h"
        if mins > 0:
            return f"{mins}m"
        return "<1m"
    except Exception:
        return ""


def make_amber_gauge(label: str, pct: float, reset_sec: float = -1, length: int = 8, is_usage: bool = False) -> str:
    """Renders a Neuromancer Amber Segmented Gauge: [LABEL ▰▰▰▰▰▱▱▱▱▱ 65% ⌛1h]"""
    try:
        pct_val = safe_float(pct, 0.0)
        pct_val = max(0.0, min(100.0, pct_val))
        filled_count = safe_int(round(pct_val * length / 100.0), 0)
        if pct_val > 0.0 and filled_count == 0:
            filled_count = 1

        # Color thresholds: usage vs remaining capacity
        if is_usage:
            # High usage triggers alert, low usage is healthy
            if pct_val > 80:
                fill_color = RED_ALERT
            elif pct_val >= 50:
                fill_color = AMBER_WARM
            else:
                fill_color = AMBER_BRIGHT
        else:
            # High remaining capacity is healthy, low remaining is critical
            if pct_val > 50:
                fill_color = AMBER_BRIGHT
            elif pct_val >= 20:
                fill_color = AMBER_WARM
            else:
                fill_color = RED_ALERT

        filled_str = f"{fill_color}{'▰' * filled_count}{RESET}"
        empty_str = f"{SHADOW_GRAY}{'▱' * (length - filled_count)}{RESET}"

        reset_str = ""
        r_sec = safe_float(reset_sec, -1.0)
        if r_sec > 0:
            r_fmt = format_reset_time(r_sec)
            if r_fmt:
                reset_str = f" {AMBER_BRIGHT}{ICON_RESET}{r_fmt}{RESET}"

        lbl_colored = f"{WHITE_BRIGHT}{label}{RESET}"
        pct_colored = f"{fill_color}{pct_val:.0f}%{RESET}"

        return f"{BRACKET_COLOR}[{RESET}{lbl_colored} {filled_str}{empty_str} {pct_colored}{reset_str}{BRACKET_COLOR}]{RESET}"
    except Exception:
        return f"[{label} N/A]"


def shorten_path(path: str, max_len: int = 25) -> str:
    if not path:
        return ""
    try:
        clean_path = path.rstrip(os.sep) if path != os.sep else path
        home = os.path.expanduser("~").rstrip(os.sep)
        if clean_path == home or clean_path.startswith(home + os.sep):
            clean_path = "~" + clean_path[len(home):]
        if len(clean_path) > max_len:
            base = os.path.basename(clean_path)
            return f"...{base}" if base else clean_path
        return clean_path
    except Exception:
        return path


def get_system_telemetry() -> tuple[str, str]:
    """Reads system RAM utilization and CPU load 1m without external dependencies."""
    ram_str = ""
    load_str = ""
    try:
        if os.path.exists("/proc/meminfo"):
            mem_total = 0
            mem_avail = None
            mem_free = 0
            mem_buffers = 0
            mem_cached = 0
            with open("/proc/meminfo", "r", encoding="utf-8") as f:
                for line in f:
                    parts = line.split()
                    if len(parts) >= 2:
                        key = parts[0]
                        if key == "MemTotal:":
                            mem_total = int(parts[1])
                        elif key == "MemAvailable:":
                            mem_avail = int(parts[1])
                        elif key == "MemFree:":
                            mem_free = int(parts[1])
                        elif key == "Buffers:":
                            mem_buffers = int(parts[1])
                        elif key == "Cached:":
                            mem_cached = int(parts[1])
            if mem_total > 0:
                if mem_avail is None:
                    mem_avail = mem_free + mem_buffers + mem_cached
                ram_pct = max(0, min(100, int((mem_total - mem_avail) * 100 / mem_total)))
                ram_str = f"{ram_pct}%"

        if hasattr(os, "getloadavg"):
            load_str = f"{os.getloadavg()[0]:.2f}"
        elif os.path.exists("/proc/loadavg"):
            with open("/proc/loadavg", "r", encoding="utf-8") as f:
                parts = f.read().split()
                if parts:
                    load_str = parts[0]
    except Exception:
        pass
    return ram_str, load_str


def _read_sysfs_text(path: str) -> str:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def get_power_telemetry(sys_power: str = "/sys/class/power_supply") -> str:
    """Reads AC mains and system Battery level safely from /sys/class/power_supply or pmset."""
    try:
        if os.path.exists(sys_power):
            ac_online = False
            bat_caps = []

            for dev in sorted(os.listdir(sys_power)):
                dev_path = os.path.join(sys_power, dev)
                if not os.path.isdir(dev_path):
                    continue

                # Ignore peripheral batteries (wireless mice, keyboards, headsets, controllers)
                scope = _read_sysfs_text(os.path.join(dev_path, "scope")).lower()
                if scope == "device":
                    continue

                dev_type = _read_sysfs_text(os.path.join(dev_path, "type")).lower()

                online_file = os.path.join(dev_path, "online")
                if (not dev_type or dev_type == "mains") and os.path.exists(online_file):
                    if _read_sysfs_text(online_file) == "1":
                        ac_online = True

                cap_file = os.path.join(dev_path, "capacity")
                if (not dev_type or dev_type == "battery") and os.path.exists(cap_file):
                    cap_txt = _read_sysfs_text(cap_file)
                    if cap_txt:
                        try:
                            bat_caps.append(max(0, min(100, int(cap_txt))))
                        except ValueError:
                            pass

            if bat_caps:
                bat_cap = round(sum(bat_caps) / len(bat_caps))
                if ac_online:
                    cap_str = f" ({bat_cap}%)" if bat_cap < 100 else ""
                    return f"{GREEN_PHOSPHOR}{ICON_PWR_AC}{cap_str}{RESET}"
                else:
                    if bat_cap >= 50:
                        c = GREEN_PHOSPHOR
                        icon = ICON_PWR_BAT
                    elif bat_cap >= 20:
                        c = AMBER_WARM
                        icon = ICON_PWR_BAT
                    else:
                        c = RED_ALERT
                        icon = ICON_PWR_LOW
                    return f"{icon} {c}{bat_cap}%{RESET}"

        if sys.platform == "darwin":
            res = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=0.5)
            if res.returncode == 0:
                match = re.search(r"(\d+)%", res.stdout)
                if match:
                    cap = int(match.group(1))
                    is_ac = "AC Power" in res.stdout
                    if is_ac:
                        cap_str = f" ({cap}%)" if cap < 100 else ""
                        return f"{GREEN_PHOSPHOR}{ICON_PWR_AC}{cap_str}{RESET}"
                    if cap >= 50:
                        c = GREEN_PHOSPHOR
                        icon = ICON_PWR_BAT
                    elif cap >= 20:
                        c = AMBER_WARM
                        icon = ICON_PWR_BAT
                    else:
                        c = RED_ALERT
                        icon = ICON_PWR_LOW
                    return f"{icon} {c}{cap}%{RESET}"
    except Exception:
        pass
    return ""


def _get_git_root_and_branch(cwd: str) -> tuple[str, str]:
    """Fetches git top-level directory and current branch (or short SHA) in a single call."""
    if not cwd or not os.path.exists(cwd):
        return "", ""
    try:
        res = subprocess.run(
            ["git", "-C", cwd, "rev-parse", "--show-toplevel", "--abbrev-ref", "HEAD"],
            capture_output=True,
            text=True,
            timeout=0.6,
        )
        if res.returncode != 0:
            return "", ""
        lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
        if len(lines) < 2:
            return lines[0] if lines else "", ""
        git_root, branch = lines[0], lines[1]
        if branch == "HEAD":
            sha_res = subprocess.run(
                ["git", "-C", cwd, "rev-parse", "--short", "HEAD"],
                capture_output=True,
                text=True,
                timeout=0.4,
            )
            if sha_res.returncode == 0 and sha_res.stdout.strip():
                branch = f"@{sha_res.stdout.strip()}"
        return git_root, branch
    except Exception:
        return "", ""


def get_git_info(cwd: str, known_branch: str = "") -> tuple[str, bool]:
    """Fast timeout-guarded git branch & dirty checker that preserves branch if status times out."""
    if not cwd or not os.path.exists(cwd):
        return "", False
    branch = known_branch
    if not branch:
        _, branch = _get_git_root_and_branch(cwd)
    if not branch:
        return "", False

    dirty = False
    try:
        status_res = subprocess.run(
            ["git", "-C", cwd, "status", "--porcelain"],
            capture_output=True,
            text=True,
            timeout=0.6,
        )
        if status_res.returncode == 0:
            dirty = bool(status_res.stdout.strip())
    except Exception:
        pass
    return branch, dirty


def get_project_name(data: dict, cwd: str, git_root: str = "") -> str:
    """Determines the project name from telemetry JSON, git root, or cwd folder name."""
    try:
        if isinstance(data, dict):
            p_name = str(data.get("project_name") or data.get("project") or data.get("workspace_name") or "").strip()
            if p_name:
                return p_name

        if git_root:
            return os.path.basename(git_root.rstrip(os.sep))

        if cwd and os.path.exists(cwd):
            resolved_root, _ = _get_git_root_and_branch(cwd)
            if resolved_root:
                return os.path.basename(resolved_root.rstrip(os.sep))

            return os.path.basename(os.path.abspath(cwd).rstrip(os.sep))
    except Exception:
        pass
    return ""


def get_orchestrator_roles(data: dict) -> tuple[str, str]:
    """Resolves orchestrator (planner) and executor models from payload or agy settings.json."""
    planner = ""
    executor = ""
    try:
        if isinstance(data, dict):
            orch = data.get("orchestrator")
            if isinstance(orch, dict):
                planner = str(orch.get("planner") or "").strip()
                executor = str(orch.get("executor") or "").strip()
            model_obj = data.get("model")
            if isinstance(model_obj, dict):
                planner = planner or str(model_obj.get("planner") or "").strip()
                executor = executor or str(model_obj.get("executor") or "").strip()
            planner = planner or str(data.get("planner") or "").strip()
            executor = executor or str(data.get("executor") or "").strip()

        if not planner or not executor:
            cfg_dir = os.environ.get("ANTIGRAVITY_CLI_DIR") or os.path.expanduser("~/.gemini/antigravity-cli")
            settings_path = os.path.join(cfg_dir, "settings.json")
            if os.path.exists(settings_path):
                with open(settings_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                orch_cfg = cfg.get("orchestrator") or {}
                if isinstance(orch_cfg, dict):
                    planner = planner or str(orch_cfg.get("planner") or "").strip()
                    executor = executor or str(orch_cfg.get("executor") or "").strip()
    except Exception:
        pass
    return planner, executor


def _short_model_name(name: str) -> str:
    short = re.sub(r"\bGemini\s+", "G", name)
    short = re.sub(r"\bClaude\s+", "", short)
    return short.strip()


def _classify_model_family(text: str) -> str:
    t = text.lower()
    if "argon" in t or "g1-pro" in t:
        return "argon"
    if any(k in t for k in ("claude", "opus", "sonnet", "gpt", "oss", "3p", "third_party")):
        return "3p"
    if any(k in t for k in ("gemini", "neon", "hydrogen", "flash")):
        return "gemini"
    return ""


def _first_not_none(d: dict, *keys):
    for k in keys:
        if k in d and d[k] is not None:
            return d[k]
    return None


def _has_valid_fraction(bucket) -> bool:
    return isinstance(bucket, dict) and bucket.get("remaining_fraction") is not None


def _extract_used_tokens(val):
    """Extracts a non-negative integer token count from an int/str or current_usage dict."""
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, dict):
        for key in ("used_tokens", "total_tokens"):
            if key in val and val[key] is not None:
                parsed = _extract_used_tokens(val[key])
                if parsed is not None:
                    return parsed
        input_tok = _extract_used_tokens(val.get("input_tokens"))
        cache_read = _extract_used_tokens(val.get("cache_read_input_tokens"))
        if cache_read is None:
            cache_read = _extract_used_tokens(val.get("cache_read_tokens"))
        cache_create = _extract_used_tokens(val.get("cache_creation_input_tokens"))
        if cache_create is None:
            cache_create = _extract_used_tokens(val.get("cache_creation_tokens"))
        parts = [input_tok, cache_read, cache_create]
        valid = [p for p in parts if p is not None]
        return sum(valid) if valid else None
    try:
        n = int(val)
        return n if n >= 0 else None
    except (ValueError, TypeError):
        return None


def _extract_cache_hit_pct(cw: dict):
    """Computes live prompt cache hit percentage (0-100) from current_usage, or None if unavailable."""
    if not isinstance(cw, dict):
        return None
    cu = cw.get("current_usage")
    src = cu if isinstance(cu, dict) else cw
    cache_read = _extract_used_tokens(src.get("cache_read_input_tokens"))
    if cache_read is None:
        cache_read = _extract_used_tokens(src.get("cache_read_tokens"))
    if cache_read is None:
        return None
    input_tok = _extract_used_tokens(src.get("input_tokens")) or 0
    cache_create = _extract_used_tokens(src.get("cache_creation_input_tokens"))
    if cache_create is None:
        cache_create = _extract_used_tokens(src.get("cache_creation_tokens")) or 0
    total_in = input_tok + cache_read + cache_create
    if total_in <= 0:
        return None
    return max(0.0, min(100.0, cache_read * 100.0 / total_in))


# ─── Render Neuromancer Deck Telemetry ─────────────────────────────────────────
def render_deck(data: dict) -> str:
    try:
        if not isinstance(data, dict):
            data = {}

        cols = safe_int(data.get("terminal_width"), 80)

        # 1. State
        state = str(data.get("agent_state") or "idle").lower()
        if state == "idle":
            state_str = f"{GREEN_PHOSPHOR}{ICON_READY} READY{RESET}"
        elif state == "thinking":
            state_str = f"{AMBER_BRIGHT}{ICON_THINKING} THINKING{RESET}"
        elif state == "working":
            state_str = f"{CYAN}{ICON_WORKING} WORKING{RESET}"
        elif state == "tool_use":
            state_str = f"{MAGENTA_NEON}{ICON_TOOL} TOOL{RESET}"
        else:
            state_str = f"{WHITE_BRIGHT}{ICON_UNKNOWN} {state.upper()}{RESET}"

        # 2. Model
        model_obj = data.get("model") or {}
        if isinstance(model_obj, dict):
            model_name = model_obj.get("display_name") or model_obj.get("id") or "AGY"
            model_id = str(model_obj.get("id") or "")
        else:
            model_name = str(model_obj or "AGY")
            model_id = ""

        is_orchestrator = "orchestrator" in model_name.lower() or "orchestrator" in model_id.lower()
        orch_planner = ""
        orch_executor = ""
        if is_orchestrator:
            orch_planner, orch_executor = get_orchestrator_roles(data)

        if is_orchestrator and (orch_planner or orch_executor):
            p_disp = orch_planner if cols >= 130 else _short_model_name(orch_planner or "?")
            e_disp = orch_executor if cols >= 130 else _short_model_name(orch_executor or "?")
            model_str = (
                f"{CYAN}{BOLD}{ICON_MODEL} Orch:{RESET} {AMBER_BRIGHT}{p_disp or '?'}{RESET}"
                f" {FRAME_COLOR}→{RESET} {CYAN}Exec:{RESET} {WHITE_BRIGHT}{e_disp or '?'}{RESET}"
            )
        else:
            model_str = f"{CYAN}{BOLD}{ICON_MODEL} {model_name}{RESET}"

        # 3 & 4. Project Name & Git Branch (supports Antigravity CLI & Claude Code workspace schema)
        ws_obj = data.get("workspace") if isinstance(data.get("workspace"), dict) else {}
        cwd = str(data.get("cwd") or ws_obj.get("current_dir") or ws_obj.get("project_dir") or "")
        vcs_obj = data.get("vcs") or {}
        vcs_branch = str(vcs_obj.get("branch") or "") if isinstance(vcs_obj, dict) else ""
        vcs_dirty = bool(vcs_obj.get("dirty", False)) if isinstance(vcs_obj, dict) else False

        explicit_proj = str(
            data.get("project_name") or data.get("project") or data.get("workspace_name") or ""
        ).strip()
        if not explicit_proj and ws_obj.get("project_dir"):
            explicit_proj = os.path.basename(str(ws_obj.get("project_dir")).rstrip(os.sep))
        git_root = ""
        detected_branch = ""
        if cwd and (not explicit_proj or not vcs_branch):
            git_root, detected_branch = _get_git_root_and_branch(cwd)

        proj_name = explicit_proj or get_project_name(data, cwd, git_root=git_root)
        proj_str = f"{MAGENTA_NEON}{ICON_PROJ} {proj_name}{RESET}" if proj_name else ""

        if not vcs_branch and cwd:
            vcs_branch, vcs_dirty = get_git_info(cwd, known_branch=detected_branch)

        git_str = ""
        if vcs_branch:
            dirty_mark = f"{RED_ALERT}*{RESET}" if vcs_dirty else ""
            branch_color = RED_ALERT if vcs_dirty else CYAN
            git_str = f"{branch_color}{ICON_VCS} {vcs_branch}{dirty_mark}{RESET}"

        # 5. Working Directory
        cwd_len = 15 if cols < 90 else 25
        cwd_short = shorten_path(cwd, max_len=cwd_len)
        cwd_str = f"{BRACKET_COLOR}{ICON_DIR} {cwd_short}{RESET}" if cwd_short else ""

        # 6. Conversation / Session ID
        conv_id = str(data.get("conversation_id") or data.get("session_id") or "")
        conv_str = f"{FRAME_COLOR}{ICON_CONV} {conv_id[:8]}{RESET}" if conv_id else ""

        # Assemble Header Parts
        row1_parts = [f"{BRACKET_COLOR}[{RESET}DECK:{state_str}{BRACKET_COLOR}]{RESET}", model_str]
        if proj_str:
            row1_parts.append(proj_str)
        if git_str:
            row1_parts.append(git_str)
        if cwd_str:
            row1_parts.append(cwd_str)
        if conv_str and cols >= 110:
            row1_parts.append(conv_str)

        # 6. Context Window Gauge & Token Ratio
        cw = data.get("context_window") or {}
        if not isinstance(cw, dict):
            cw = {}

        in_t = safe_int(_first_not_none(cw, "total_input_tokens", "input_tokens"), 0)
        out_t = safe_int(_first_not_none(cw, "total_output_tokens", "output_tokens"), 0)
        ctx_size = safe_int(_first_not_none(cw, "context_window_size", "max_tokens", "token_limit"), 0)

        rem_raw = cw.get("remaining_percentage")
        used_pct_raw = cw.get("used_percentage")
        explicit_used = _extract_used_tokens(cw.get("used_tokens"))
        if explicit_used is None:
            explicit_used = _extract_used_tokens(cw.get("current_usage"))

        rem_pct = safe_float(rem_raw, -1.0)
        used_pct = safe_float(used_pct_raw, -1.0)
        payload_used_pct = -1.0
        if rem_pct >= 0.0:
            payload_used_pct = max(0.0, min(100.0, 100.0 - rem_pct))
        elif used_pct >= 0.0:
            payload_used_pct = max(0.0, min(100.0, used_pct))

        if explicit_used is not None and (explicit_used > 0 or (payload_used_pct <= 0.0 and in_t == 0)):
            ctx_used = explicit_used
            if ctx_size > 0:
                ctx_used_pct = max(0.0, min(100.0, ctx_used * 100.0 / ctx_size))
            else:
                ctx_used_pct = max(0.0, payload_used_pct)
        elif payload_used_pct >= 0.0:
            ctx_used_pct = payload_used_pct
            ctx_used = int(round(ctx_size * (ctx_used_pct / 100.0))) if ctx_size > 0 else in_t
        else:
            ctx_used = in_t
            ctx_used_pct = max(0.0, min(100.0, ctx_used * 100.0 / ctx_size)) if ctx_size > 0 else 0.0

        gauge_len = 8 if cols >= 120 else 6
        ctx_gauge = make_amber_gauge("CTX", ctx_used_pct, length=gauge_len, is_usage=True)

        tok_info = ""
        if ctx_used > 0 or ctx_size > 0:
            if ctx_size > 0:
                tok_usage_str = f"{format_tokens(ctx_used)} / {format_tokens(ctx_size)}"
            else:
                tok_usage_str = f"{format_tokens(ctx_used)}"

            tok_info = f" {CYAN}{tok_usage_str}{RESET}"

        ctx_section = f"{ctx_gauge}{tok_info}"

        # 6b. Prompt Cache Hit Rate Gauge
        cache_gauge = ""
        cache_hit_pct = _extract_cache_hit_pct(cw)
        if cache_hit_pct is not None:
            if cols >= 135:
                cache_gauge = make_amber_gauge("CACHE", cache_hit_pct, length=5, is_usage=False)
            else:
                if cache_hit_pct > 50:
                    c_col = AMBER_BRIGHT
                elif cache_hit_pct >= 20:
                    c_col = AMBER_WARM
                else:
                    c_col = RED_ALERT
                cache_gauge = f"{BRACKET_COLOR}[{RESET}{WHITE_BRIGHT}CACHE{RESET} {c_col}{cache_hit_pct:.0f}%{RESET}{BRACKET_COLOR}]{RESET}"

        # 6c. Cumulative Session I/O Badge
        io_badge = ""
        if (in_t > 0 or out_t > 0) and cols >= 115:
            io_badge = f"{BRACKET_COLOR}[{RESET}{WHITE_BRIGHT}IO{RESET} ↑{format_tokens(in_t)} ↓{format_tokens(out_t)}{BRACKET_COLOR}]{RESET}"

        # 7. Quota Gauges (Adaptive Dynamic Resolution: Argon, Gemini, 3P, Custom)
        quota_data = data.get("quota") or {}
        if not isinstance(quota_data, dict):
            quota_data = {}

        quota_parts = []
        if is_orchestrator:
            family = (
                _classify_model_family(orch_planner)
                or _classify_model_family(orch_executor)
                or _classify_model_family(f"{model_name} {model_id}")
                or "gemini"
            )
        else:
            family = _classify_model_family(f"{model_name} {model_id}") or "3p"

        is_argon = family == "argon"
        is_3p = family == "3p"

        found_5h = None
        found_wk = None

        if is_argon:
            # Check Argon-specific buckets first
            for k, b in quota_data.items():
                if not _has_valid_fraction(b):
                    continue
                k_lower = k.lower()
                if "argon" in k_lower:
                    if "5h" in k_lower or "rolling" in k_lower or "short" in k_lower:
                        found_5h = ("ARGON 5H" if cols >= 120 else "5H", b)
                    elif "week" in k_lower or "7d" in k_lower or "wk" in k_lower:
                        found_wk = ("ARGON 7D" if cols >= 120 else "7D", b)
                    elif found_wk is None:
                        found_wk = ("ARGON" if cols >= 120 else "7D", b)

        elif is_3p:
            # Third-party model check
            for k, b in quota_data.items():
                if not _has_valid_fraction(b):
                    continue
                k_lower = k.lower()
                if any(tok in k_lower for tok in ("3p", "third_party", "claude", "opus", "sonnet", "gpt")):
                    if "5h" in k_lower or "rolling" in k_lower or "short" in k_lower:
                        found_5h = ("3P 5H" if cols >= 120 else "5H", b)
                    elif "week" in k_lower or "7d" in k_lower or "wk" in k_lower:
                        found_wk = ("3P 7D" if cols >= 120 else "7D", b)

        # Fallback to standard Gemini buckets if not found
        if not found_5h:
            g_5h = quota_data.get("gemini-5h")
            if _has_valid_fraction(g_5h):
                found_5h = ("5H", g_5h)

        if not found_wk:
            g_wk = quota_data.get("gemini-weekly")
            if _has_valid_fraction(g_wk):
                found_wk = ("7D", g_wk)

        # Dynamic heuristic match for remaining unmatched buckets
        if not found_5h or not found_wk:
            for k, b in quota_data.items():
                if not _has_valid_fraction(b):
                    continue
                k_lower = k.lower()
                if not found_5h and ("5h" in k_lower or "short" in k_lower):
                    found_5h = ("5H", b)
                elif not found_wk and ("week" in k_lower or "7d" in k_lower):
                    found_wk = ("7D", b)

        # Render resolved primary gauges
        for item in [found_5h, found_wk]:
            if not item:
                continue
            lbl, b_data = item
            frac = b_data.get("remaining_fraction")
            if frac is not None:
                val = safe_float(frac, -1.0)
                if val >= 0:
                    pct = val * 100.0
                    r_sec = safe_float(b_data.get("reset_in_seconds"), -1.0)
                    quota_parts.append(make_amber_gauge(lbl, pct, reset_sec=r_sec, length=6))

        # Dynamic fallback: if no standard buckets matched, render up to 2 arbitrary buckets
        if not quota_parts and quota_data:
            for k, b_data in quota_data.items():
                if not _has_valid_fraction(b_data):
                    continue
                val = safe_float(b_data.get("remaining_fraction"), -1.0)
                if val >= 0:
                    pct = val * 100.0
                    r_sec = safe_float(b_data.get("reset_in_seconds"), -1.0)
                    raw_lbl = k.upper().replace("_", " ").replace("-", " ")
                    lbl = raw_lbl[:8].strip()
                    quota_parts.append(make_amber_gauge(lbl, pct, reset_sec=r_sec, length=6))
                    if len(quota_parts) >= 2:
                        break

        # 7b. Session Cost Badge (Claude Code / API-billed payloads)
        cost_badge = ""
        cost_obj = data.get("cost")
        if isinstance(cost_obj, dict):
            cost_val = safe_float(cost_obj.get("total_cost_usd"), -1.0)
            if cost_val >= 0.0:
                cost_fmt = f"${cost_val:.2f}" if (cost_val == 0.0 or cost_val >= 0.01) else f"${cost_val:.4f}"
                cost_badge = f"{BRACKET_COLOR}[{RESET}{WHITE_BRIGHT}COST{RESET} {AMBER_BRIGHT}{cost_fmt}{RESET}{BRACKET_COLOR}]{RESET}"

        # 8. System Resources Badge (only collect when terminal is wide enough)
        sys_badge = ""
        if cols >= 120:
            ram_str, load_str = get_system_telemetry()
            if ram_str and load_str:
                sys_badge = f"{BRACKET_COLOR}[{RESET}{WHITE_BRIGHT}SYS{RESET} ram:{ram_str} ld:{load_str}{BRACKET_COLOR}]{RESET}"
            elif load_str:
                sys_badge = f"{BRACKET_COLOR}[{RESET}{WHITE_BRIGHT}SYS{RESET} ld:{load_str}{BRACKET_COLOR}]{RESET}"

        # 9. Tasks / Subagents / Sandbox
        task_cnt = safe_int(data.get("task_count"), 0)
        sub_cnt = len(data.get("subagents") or []) if isinstance(data.get("subagents"), list) else 0
        art_cnt = safe_int(data.get("artifact_count"), 0)
        sb_obj = data.get("sandbox") or {}
        sb_enabled = bool(sb_obj.get("enabled", False)) if isinstance(sb_obj, dict) else False

        deck_status = []
        if task_cnt > 0 or sub_cnt > 0 or art_cnt > 0:
            deck_status.append(f"tsk:{task_cnt} sub:{sub_cnt} art:{art_cnt}")
        if sb_enabled:
            deck_status.append("sandbox:ON")

        deck_badge = ""
        if deck_status and cols >= 140:
            deck_badge = f"{BRACKET_COLOR}[{RESET}{WHITE_BRIGHT}DECK{RESET} {' '.join(deck_status)}{BRACKET_COLOR}]{RESET}"

        # 10. Power / Battery Badge (only collect when terminal is wide enough)
        pwr_badge = ""
        if cols >= 150:
            pwr_str = get_power_telemetry()
            if pwr_str:
                pwr_badge = f"{BRACKET_COLOR}[{RESET}{WHITE_BRIGHT}PWR{RESET} {pwr_str}{BRACKET_COLOR}]{RESET}"

        sep = f" {FRAME_COLOR}·{RESET} "
        dash_sep = f" {FRAME_COLOR}──{RESET} "

        # Layout Selection (2-line default, 3-line when cols < 100)
        if cols >= 100:
            # 2-Line Standard Layout
            row1 = f"{FRAME_COLOR}┌─{RESET} " + sep.join(row1_parts)

            row2_parts = [ctx_section]
            if cache_gauge:
                row2_parts.append(cache_gauge)
            if io_badge:
                row2_parts.append(io_badge)
            if quota_parts:
                row2_parts.append(dash_sep.join(quota_parts))
            if cost_badge:
                row2_parts.append(cost_badge)
            if sys_badge:
                row2_parts.append(sys_badge)
            if deck_badge:
                row2_parts.append(deck_badge)
            if pwr_badge:
                row2_parts.append(pwr_badge)

            row2 = f"{FRAME_COLOR}└─{RESET} " + dash_sep.join(row2_parts)
            return f"{row1}\n{row2}"

        else:
            # < 100 cols: 3-Line Responsive Wrapped Layout
            line1 = f"{FRAME_COLOR}┌─{RESET} " + sep.join(row1_parts)
            line2 = f"{FRAME_COLOR}├─{RESET} {ctx_section}"

            line3_parts = []
            if cache_gauge:
                line3_parts.append(cache_gauge)
            if quota_parts:
                line3_parts.append(dash_sep.join(quota_parts))
            if cost_badge:
                line3_parts.append(cost_badge)

            if line3_parts:
                line3 = f"{FRAME_COLOR}└─{RESET} " + dash_sep.join(line3_parts)
                return f"{line1}\n{line2}\n{line3}"
            else:
                line2_alt = f"{FRAME_COLOR}└─{RESET} {ctx_section}"
                return f"{line1}\n{line2_alt}"

    except Exception:
        # Ultimate fail-safe fallback with vibrant colors
        return f"{BRACKET_COLOR}┌─[{RESET}DECK:{GREEN_PHOSPHOR}● READY{RESET}{BRACKET_COLOR}]{RESET} {CYAN}{BOLD}⚡ AGY Neuromancer Statusline{RESET}\n{FRAME_COLOR}└─{RESET} {BRACKET_COLOR}[{RESET}{WHITE_BRIGHT}NEURAL.HUD Online{RESET}{BRACKET_COLOR}]{RESET}"


# ─── Main Streaming Input Receiver ─────────────────────────────────────────────
def main():
    try:
        if not sys.stdin.isatty():
            input_text = sys.stdin.read()
            if input_text.strip():
                decoder = json.JSONDecoder()
                idx = 0
                n = len(input_text)
                last_data = None
                while idx < n:
                    while idx < n and input_text[idx].isspace():
                        idx += 1
                    if idx >= n:
                        break
                    try:
                        data, end_idx = decoder.raw_decode(input_text, idx)
                        if isinstance(data, dict):
                            last_data = data
                        idx = end_idx
                    except json.JSONDecodeError:
                        break

                if last_data:
                    print(render_deck(last_data))
                    return

        print("\033[90m┌─ [DECK:READY] Neuromancer Telemetry HUD\n└─ [NEURAL.HUD Standby]\033[0m")
    except Exception:
        print("\033[90m┌─ [DECK:READY] Neuromancer Telemetry HUD\n└─ [NEURAL.HUD Online]\033[0m")


if __name__ == "__main__":
    main()
