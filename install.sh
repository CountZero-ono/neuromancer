#!/bin/bash
# Neuromancer — 1-Step Installer Script for Antigravity CLI
set -euo pipefail

TARGET_DIR="$HOME/.antigravity"
SETTINGS_FILE="$HOME/.gemini/antigravity-cli/settings.json"
REPO_RAW_URL="https://raw.githubusercontent.com/CountZero-ono/neuromancer/main/status.py"
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]:-$0}")" 2>/dev/null && pwd || true)"

echo "⚡ Installing Neuromancer Cyberpunk Statusline HUD..."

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

# Ensure settings.json points to statusline.sh
if [ -f "$SETTINGS_FILE" ]; then
  echo "🔧 Verifying $SETTINGS_FILE statusLine configuration..."
  python3 - "$SETTINGS_FILE" "$TARGET_DIR/statusline.sh" << 'PYEOF'
import json
import os
import sys
import tempfile

settings_path, cmd = sys.argv[1], sys.argv[2]
with open(settings_path, "r", encoding="utf-8") as f:
    cfg = json.load(f)
if not isinstance(cfg, dict):
    cfg = {}
sl = cfg.get("statusLine")
if not isinstance(sl, dict):
    sl = {}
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
fi

echo "✅ Neuromancer installed successfully!"
echo "Enjoy your Cyberpunk Onyx Telemetry Deck!"
