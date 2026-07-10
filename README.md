# RoAgent 🎮📊

An AI agent that researches the Roblox game market for you: it scans the
front-page charts, estimates how much money games are making, tracks which
trends (brainrot memes, "steal/grow" waves, anime riffs, ...) are rising or
dying, cross-checks everything against third-party trackers and social media
via live web search, and hands you a markdown intelligence report with
concrete "build this next" opportunities.

## What one `scan` does

1. **Charts** — pulls `top-trending`, `up-and-coming`, `top-playing-now`, and
   `top-revisited` from Roblox's public explore API (sponsored/ad slots are
   filtered out).
2. **Enrichment** — batch-fetches visits, favorites, votes, age, genre, and
   creator for every game; does a gamepass deep-dive (count + real Robux
   prices) on the top games by concurrent players.
3. **Revenue bands** — transparent heuristic estimates
   (`DAU ≈ CCU × 15–25`, ARPDAU band picked from monetization depth). Every
   report prints the assumptions; these are *estimates*, and step 4
   cross-checks them.
4. **AI analyst** — Claude (Opus 4.8) with the web-search tool reads the scan
   and researches the open web: RoMonitor Stats / press coverage for revenue
   reality-checks, TikTok/YouTube/X/Reddit for meme waves that haven't hit
   the charts yet. It outputs trend clusters, opportunity briefs (core loop,
   monetization plan with Robux price points, scope, trend window), and IP/
   moderation risk flags.
5. **Velocity** — every scan is stored in SQLite (`data/snapshots.db`); from
   the second run onward the report shows fastest CCU risers, new chart
   entrants, and title-keyword momentum. Run it daily (cron it!) and the
   trend detection gets sharper.

## Setup

```sh
cd RoAgent
uv venv && uv pip install -e .        # or: pip install -e .
export ANTHROPIC_API_KEY=sk-ant-...   # needed for the AI analyst step
```

## Usage

```sh
.venv/bin/roagent scan                 # full scan + AI analysis -> reports/<timestamp>.md
.venv/bin/roagent scan --no-ai         # data-only report (no API key needed)
.venv/bin/roagent scan --json          # also dump the raw scan payload
.venv/bin/roagent scan --quiet         # don't stream the AI analysis to stderr
.venv/bin/roagent scan --games-per-sort 20
```

Reports land in `reports/`. Roblox APIs are public — no Roblox auth needed.

### Run it daily

```sh
# crontab -e  — every day at 9am
0 9 * * * cd /Users/rayyanhai/RoAgent && .venv/bin/roagent scan --quiet
```

## Cost

The data scan is free. The AI analyst pass uses Claude Opus 4.8 with up to
10 web searches; a typical run is roughly 30–80K input + a few K output
tokens — on the order of **$0.50–$2 per report**. Tune `MODEL`,
`MAX_TOKENS`, and `WEB_SEARCH_MAX_USES` in `roagent/config.py`.

## Honest limitations

- Roblox does not publish per-game revenue. The bands here are heuristics;
  the AI pass cites third-party trackers where they exist, but treat all
  dollar figures as directional.
- Gamepasses are only one monetization surface — developer products (in-game
  purchases) aren't publicly enumerable, so heavy-devproduct games can be
  underestimated.
- Trend velocity needs history: the first scan has no deltas.
