#!/bin/bash
# Neuromancer — 1-Step Installer Script for Antigravity CLI & Claude Code
# Usage: ./install.sh [--agy | --claude | --all]
set -euo pipefail

TARGET_DIR="$HOME/.antigravity"
AGY_SETTINGS="$HOME/.gemini/antigravity-cli/settings.json"
CLAUDE_SETTINGS="$HOME/.claude/settings.json"
REPO_RAW_URL="https://raw.githubusercontent.com/CountZero-ono/neuromancer/main/status.py"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || true)"

CONFIGURE_AGY=1
CONFIGURE_CLAUDE=0

for arg in "$@"; do
  case "$arg" in
    --claude)
      CONFIGURE_AGY=0
      CONFIGURE_CLAUDE=1
      ;;
    --all)
      CONFIGURE_AGY=1
      CONFIGURE_CLAUDE=1
      ;;
    --agy)
      CONFIGURE_AGY=1
      ;;
  esac
done

echo "⚡ Installing Neuromancer Telemetry Statusline..."

# Create target directory
mkdir -p "$TARGET_DIR"

# Backup existing statusline.sh if present
if [ -f "$TARGET_DIR/statusline.sh" ]; then
  cp "$TARGET_DIR/statusline.sh" "$TARGET_DIR/statusline.sh.bak.$(date +%Y%m%d_%H%M%S)"
fi

# Copy engine files (or download when piped via curl | bash)
if [ -n "$SCRIPT_DIR" ] && [ -f "$SCRIPT_DIR/status.py" ]; then
  cp "$SCRIPT_DIR/status.py" "$TARGET_DIR/status.py"
else
  echo "⬇️  Downloading status.py from GitHub..."
  curl -fsSL "$REPO_RAW_URL" -o "$TARGET_DIR/status.py"
fi
chmod +x "$TARGET_DIR/status.py"

# Write statusline.sh wrapper
cat << 'EOF' > "$TARGET_DIR/statusline.sh"
#!/bin/bash
exec python3 "$HOME/.antigravity/status.py" "$@"
EOF
chmod +x "$TARGET_DIR/statusline.sh"

update_json_settings() {
  local settings_path="$1"
  local mode="$2"
  mkdir -p "$(dirname "$settings_path")"
  python3 - "$settings_path" "$TARGET_DIR/statusline.sh" "$mode" << 'PYEOF'
import json
import os
import sys
import tempfile

settings_path, cmd, mode = sys.argv[1], sys.argv[2], sys.argv[3]
cfg = {}
if os.path.exists(settings_path):
    with open(settings_path, "r", encoding="utf-8") as f:
        loaded = json.load(f)
        if isinstance(loaded, dict):
            cfg = loaded

sl = cfg.get("statusLine")
if not isinstance(sl, dict):
    sl = {}

if mode == "claude":
    sl["type"] = "command"
    sl["command"] = cmd
else:
    sl["command"] = cmd
    sl["enabled"] = True

cfg["statusLine"] = sl
fd, tmp_path = tempfile.mkstemp(dir=os.path.dirname(settings_path), suffix=".tmp")
try:
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
        f.write("\n")
    os.replace(tmp_path, settings_path)
except Exception:
    if os.path.exists(tmp_path):
        os.unlink(tmp_path)
    raise
PYEOF
}

if [ "$CONFIGURE_AGY" -eq 1 ] && [ -f "$AGY_SETTINGS" ]; then
  echo "🔧 Configuring Antigravity CLI ($AGY_SETTINGS)..."
  update_json_settings "$AGY_SETTINGS" "agy"
fi

if [ "$CONFIGURE_CLAUDE" -eq 1 ]; then
  echo "🔧 Configuring Claude Code ($CLAUDE_SETTINGS)..."
  update_json_settings "$CLAUDE_SETTINGS" "claude"
fi

echo "✅ Neuromancer installed successfully!"
if [ "$CONFIGURE_CLAUDE" -eq 0 ] && [ -d "$HOME/.claude" ]; then
  echo "Tip: Run './install.sh --claude' (or '--all') to also enable Neuromancer in Claude Code."
fi
