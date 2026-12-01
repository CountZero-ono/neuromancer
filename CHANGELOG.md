# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.7.0] - 2026-12-02

### Added
- **Prompt Cache Hit-Rate Gauge (`[CACHE]`)**: Computes live turn cache hit percentage (`cache_read / (input + cache_read + cache_creation)`) and renders a 5-block amber-to-crimson gauge (`[CACHE ▰▰▰▰▱ 82%]` on terminals ≥135 cols, compact `[CACHE 82%]` below, hidden when cache fields are absent).
- **Gemini Cache Key Aliases**: Extended `_extract_used_tokens()` and `_extract_cache_hit_pct()` to accept both Claude-style (`cache_read_input_tokens`, `cache_creation_input_tokens`) and Gemini-style (`cache_read_tokens`, `cache_creation_tokens`) keys without double-counting.
- **Expanded Test Suite**: Added regression tests in `tests/test_status.py` (18 tests total) covering `CTX` percentage sync, minimum 1-block gauge floor, `[CACHE]` wide/compact/cold rendering, and `[IO]` badge width gating.

### Changed
- **Dedicated Session I/O Badge (`[IO ↑... ↓...]`)**: Separated cumulative session input/output tokens out of `CTX` parentheses into their own `[IO ↑... ↓...]` badge (shown on terminals ≥115 cols) so cumulative session totals are never mistaken for a breakdown of the live context window.
- **Minimum Lit Gauge Block**: `make_amber_gauge()` now lights at least 1 block for any non-zero percentage (`> 0%`) so low active usage (e.g. `3%`) doesn't render as an empty bar.

### Fixed
- **Context Percentage vs. Token Ratio Desync**: Derived `CTX` percentage directly from `ctx_used / ctx_size` whenever live `current_usage` and window size are both present (preventing stale or cumulative `remaining_percentage` values from contradicting the displayed `X / 1M` ratio), and computed fallback percentage from `in_t / ctx_size` when `remaining_percentage` is `"N/A"`.

## [1.6.0] - 2026-11-30

### Added
- **Claude Code `statusLine` Compatibility**: Added native support for Claude Code's stdin telemetry JSON (`workspace.current_dir`, `workspace.project_dir`, `session_id`, and `[COST $X.XX]` badge from `cost.total_cost_usd`).
- **Installer CLI Targets (`install.sh`)**: Added `--claude` and `--all` flags to atomically configure `~/.claude/settings.json` alongside Antigravity CLI's `settings.json`.
- **Homebrew Tap Support**: Documented `brew install CountZero-ono/tap/neuromancer` for macOS and Linux users.

## [1.5.1] - 2026-11-30

### Fixed
- **Context Token Ratio Showing `0 / 1M` With `current_usage` Object**: Added `_extract_used_tokens()` in `status.py` to properly parse nested `current_usage` dictionaries (`input_tokens + cache_read_input_tokens + cache_creation_input_tokens`) and ignore non-numeric `"N/A"` values instead of falling back to `0`. Added regression tests in `tests/test_status.py`.

## [1.5.0] - 2026-11-30

### Added
- **Zero-Dependency Test Suite**: Added `tests/test_status.py` (13 `unittest` cases) covering path shortening, peripheral battery filtering, dual-battery averaging, Git timeout resilience, compaction context ratios, Argon/3P quota matching, malformed payloads, narrow layouts, and multi-JSON streaming.
- **Reproducible Screenshot Generator**: Added `scripts/generate_screenshots.py` (headless Chromium + Pillow) and 4 fresh 2x retina screenshots (`preview.png`, `02-orchestrator.png`, `03-narrow.png`, `04-themes.png`).

### Changed
- **README Rewrite**: Rewrote `README.md` in a clean, human, screenshot-led style (matching TagDeck), removing emoji clutter and replacing the outdated v1.0.0 preview image.
- **Installer Reliability (`install.sh`)**: Fixed `curl | bash` remote installation by downloading `status.py` from GitHub when not present locally, and replaced the optional `jq` step with an atomic Python 3 updater for `settings.json`.
- **Telemetry Performance**: Combined Git root + branch lookup into one `rev-parse` call, used `os.getloadavg()` (Linux + macOS), gated `SYS`/`PWR` collection by terminal width, and switched `main()` to offset-based `raw_decode()`.

### Fixed
- **Peripheral Battery Filtering**: Ignored `scope == Device` wireless peripherals in `/sys/class/power_supply`, enforced `Mains`/`Battery` types, averaged dual system batteries, and wired power icons into the `unicode`/`nerd`/`ascii` themes.
- **Context & Quota Edge Cases**: Derived `CTX` percentage when `remaining_percentage` is omitted, preferred percentage-based estimate over cumulative `total_input_tokens` after compaction, preserved branch names when `git status` times out, handled detached `HEAD` short SHAs, fixed `shorten_path()` trailing-slash and sibling-home bugs, and matched `claude`/`opus`/`sonnet`/`gpt` 3P quota keys.

## [1.4.1] - 2026-11-22

### Fixed
- **Context Ratio Fallback After Compaction**: Updated `ctx_used` fallback in `status.py` to use live `input_tokens` (or `ctx_size * ctx_used_pct`) instead of `in_t + out_t` when `used_tokens`/`current_usage` are omitted, preventing cumulative session `output_tokens` from inflating the `CTX` ratio (e.g. showing `566.3k / 1M` when live context is `5%`).

## [1.4.0] - 2026-11-22

### Added
- **Orchestrator & Executor Telemetry**: Automatically detects Antigravity CLI Orchestrator mode and displays both the active **Orchestrator (Planner)** and **Executor** models (`⚡ Orch: ... → Exec: ...`) from the telemetry payload or `~/.gemini/antigravity-cli/settings.json`, with compact model shortening on narrow terminals (`<130` cols).

### Fixed
- **Orchestrator & 3P Quota Bucket Resolution**: Replaced the `"gemini" not in model_name` heuristic with `_classify_model_family()` so Gemini, Argon, and 3P (Claude Opus/Sonnet, GPT-OSS) Orchestrator/Executor combinations resolve their respective `5H` / `7D` / `ARGON` quota buckets accurately.

## [1.3.1] - 2026-10-26

### Fixed
- **Inverted Context Gauge Thresholds**: Fixed inverted alert thresholds in `make_amber_gauge()` by adding an `is_usage=True` mode for CTX. Low context usage (<50%) now correctly renders healthy bright amber instead of falsely triggering crimson Red Alert. Red Alert is now reserved for high context saturation (>80%).

## [1.3.0] - 2026-10-22

### Added
- **3-Tier Icon Engine & Zero-Tofu Compatibility**: Added themeable icon presets (`unicode` as default, `nerd`, `ascii`) configurable via `NEUROMANCER_ICONS` environment variable or `~/.config/neuromancer/config.json`.
- **Universal Zero-Dependency Default (`unicode`)**: Replaced Nerd Font Private Use Area (PUA) glyphs (`\uea83` directory icon, `\U000f036a` conversation icon) with standard Unicode symbols (`📁` folder, `💬` conversation), eliminating broken tofu blocks on unpatched terminals (macOS Terminal, Windows Terminal, vanilla Linux distros).
- **Nerd Font Preset (`nerd`)**: Preserved full PUA glyphs (``, `󰍪`, ``) for riced setups with patched Nerd Fonts v3.
- **Minimalist ASCII Preset (`ascii`)**: Added plain-text symbol set (`»`, `#`, `git:`) for monochrome minimalists and low-overhead serial/SSH sessions.

## [1.2.0] - 2026-10-17

### Added
- **Gemini 4 Argon Dedicated Quota Support**: Added dynamic bucket resolution for Google's separate weekly Argon allowance (`[ARGON 7D]`), preventing deep reasoning and agentic coding loops from masking Flash limits.
- **Adaptive Quota Engine**: Intelligent bucket discovery matching active models (Gemini 4 Argon, standard Gemini Flash/Pro, 3P models like Claude/Sonnet) with automatic fallback to arbitrary backend pools if Google renames telemetry keys.

### Changed
- Refactored quota parser from hardcoded static keys (`gemini-5h`, `3p-5h`) to model-aware heuristic matcher with null-safe numeric guards.

## [1.1.0] - 2026-08-09

### Added
- **Project Telemetry Badge**: Auto-detects project workspace from telemetry JSON, Git repository root, or directory fallback (`📦 neuromancer`).

## [1.0.1] - 2026-08-04

### Added
- **Context Ceiling & Token Ratio**: Exact context window ceiling (`132k / 1M`) with input/output token breakdown indicators (`(↑120k ↓12k)`).
- **Responsive Adaptive HUD**: Automatically wraps into a 3-line tree layout on narrow terminals (<100 columns).

### Fixed
- Type-safe numeric casts for resumed sessions with `null` or `'N/A'` quota attributes.

## [1.0.0] - 2026-08-02

### Added
- Initial release of Neuromancer Cyberpunk Telemetry Deck & Statusline for Antigravity CLI.
- High-density Onyx deck HUD with dynamic Amber indicator gauges for Context Window and rolling quotas (`5H` and `7D`).
- Battery and AC mains power diagnostics via `/sys/class/power_supply` and macOS `pmset`.
- 1-step installation script auto-configuring `settings.json`.
