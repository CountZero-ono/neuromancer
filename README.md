# Neuromancer

**For people who live in Antigravity CLI or Claude Code and want to know where their session stands at a glance.**

You're forty minutes deep into a refactor. Somewhere along the way your context window crept past 80%, your 5-hour quota is about to hit the wall, you're not sure if you're on `main` or a feature branch, and you forgot you switched into Orchestrator mode two tasks ago.

Neuromancer is a quiet, fast statusline that puts the whole picture at the bottom of your terminal. Two lines on a normal screen, three on a narrow split. Works with **Antigravity CLI** and **Claude Code**. No patched fonts required, no third-party packages, and nothing that can crash your prompt.

Free and open source, for **Linux and macOS**.

![Neuromancer running in a standard Antigravity CLI session](assets/preview.png)

---

## What it feels like

**Know your context, cache, and session burn at a glance.** See how full your live context window is as both a gauge and an exact token count (`180k / 1M`), right alongside a live **`CACHE`** hit-rate gauge so you immediately spot when your prompt cache drops, and a dedicated **`IO`** badge tracking cumulative session input and output tokens. Context stays calm amber while you have room, shifts warm past halfway, turns red past 80%, and stays honest after compaction.

**Both quotas, both timers.** Tracks your rolling 5-hour limit and your 7-day allowance side by side, with countdowns to reset. Switch from standard Gemini to Gemini 4 Argon or a third-party model like Claude or GPT, and it follows the right quota buckets automatically.

**See both halves of Orchestrator mode.** When you're running a planner and an executor together, Neuromancer shows both models (`Orch: ... → Exec: ...`) right in the bar, shortening the names automatically when your terminal gets tight.

![Orchestrator mode showing planner and executor models with Argon quotas](assets/02-orchestrator.png)

**Fits the window you actually have.** Wide monitor? You get two crisp lines with system RAM, CPU load, active tasks and subagents, sandbox state, and laptop battery or AC power. Narrow split under 100 columns? It folds cleanly into a three-line layout so nothing wraps into garbage.

![Three-line responsive layout in a narrow terminal split](assets/03-narrow.png)

**Your repo, without the lag.** Shows your project name, current Git branch (or short commit hash on a detached HEAD), and a dirty marker when you have uncommitted changes — without stalling your terminal on large repositories.

**Laptop-aware, desktop-quiet.** On a laptop, it shows whether you're on AC power or battery percentage (averaging dual batteries if you have them). On a desktop — even with a wireless mouse or headset plugged in — it stays out of the way.

**Works in any terminal, out of the box.** Uses standard Unicode symbols by default so you never see missing-glyph boxes on a fresh machine. Prefer Nerd Fonts, or plain ASCII over SSH? Switch it in one line.

![Unicode, Nerd Font, and ASCII icon themes side by side](assets/04-themes.png)

---

## Get Neuromancer

**With Homebrew (macOS & Linux):**

```bash
brew install CountZero-ono/tap/neuromancer
```

**Or install directly in one step** (copies the engine to `~/.antigravity/` and wires up your CLI settings):

```bash
# Antigravity CLI (default):
curl -fsSL https://raw.githubusercontent.com/CountZero-ono/neuromancer/main/install.sh | bash

# Claude Code:
curl -fsSL https://raw.githubusercontent.com/CountZero-ono/neuromancer/main/install.sh | bash -s -- --claude

# Both Antigravity CLI and Claude Code:
curl -fsSL https://raw.githubusercontent.com/CountZero-ono/neuromancer/main/install.sh | bash -s -- --all
```

Or clone and install locally:

```bash
git clone https://github.com/CountZero-ono/neuromancer.git
cd neuromancer
./install.sh          # or ./install.sh --claude / --all
```

---

## Make it yours

Pick an icon theme with an environment variable in your `~/.bashrc` or `~/.zshrc`:

```bash
export NEUROMANCER_ICONS="unicode"  # Default: standard symbols, works everywhere
# export NEUROMANCER_ICONS="nerd"   # For terminals with patched Nerd Fonts v3
# export NEUROMANCER_ICONS="ascii"  # Plain text symbols for minimal or SSH sessions
```

Or save it in `~/.config/neuromancer/config.json`:

```json
{
  "icons": "unicode"
}
```

### Reading the gauges

| State | Quota Left / Cache Hit | Context Used | Color |
| :--- | :--- | :--- | :--- |
| **Healthy** | `> 50%` | `< 50%` | Bright Amber (`ANSI 214`) |
| **Warning** | `20% – 50%` | `50% – 80%` | Warm Amber (`ANSI 208`) |
| **Critical** | `< 20%` | `> 80%` | Crimson Red (`ANSI 196`) |

---

## Why pure Python, with zero dependencies?

On purpose. A statusline runs on every turn of your session. It shouldn't need a virtual environment, a package manager, a Nerd Font install, or luck when a telemetry field comes back `null` or `"N/A"`. Pure Python 3 starts fast, reads your machine's stats directly, and falls back cleanly no matter what gets piped into it.

---

## For developers

Everything lives in [status.py](status.py) and [install.sh](install.sh). Release history is in [CHANGELOG.md](CHANGELOG.md).

<details>
<summary>Run the test suite</summary>

```bash
python3 -m unittest discover -s tests -v
```

</details>

## License

Free and open source under the MIT License.
