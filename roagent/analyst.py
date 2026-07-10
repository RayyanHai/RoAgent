"""AI analyst: Claude + web search over the scan data.

Takes the structured market scan (charts, velocity, revenue bands,
monetization signals) and produces the intelligence layer: trend clusters,
cross-checked revenue context from third-party sites (RoMonitor Stats etc.),
social-signal reads (TikTok/X/YouTube/Reddit buzz), and concrete
build-this-next opportunities.
"""

from __future__ import annotations

import json
import os
import sys

import anthropic

from roagent import config

SYSTEM_PROMPT = """\
You are a Roblox market analyst working for an indie developer who wants to \
ship games that ride current trends and make money. You are given a fresh \
structured scan of the Roblox front-page charts (concurrent players, votes, \
favorites, growth velocity vs the previous scan, gamepass/monetization \
signals, and heuristic revenue bands).

Your job:
1. TREND CLUSTERS — group the charting/rising games into named trends \
(meme/"brainrot" waves, genre waves like "steal/grow" games, anime IP riffs, \
horror, battlegrounds, dress-up/social, etc.). For each cluster: which games \
anchor it, whether it is early/peaking/declining, and the signal behind that \
call.
2. REVENUE REALITY CHECK — use web search to cross-reference the biggest and \
fastest-rising games against third-party trackers (romonitorstats.com, \
Rolimon's, gamalytic-style coverage, news reports of Roblox earnings). Where \
tracker data or reporting exists, cite it and compare against the heuristic \
bands in the scan. Be explicit about what is estimated vs reported.
3. SOCIAL SIGNAL — search for what is blowing up around Roblox right now on \
TikTok/YouTube/X/Reddit (memes, sounds, creators) that has not fully hit the \
charts yet. This is where the alpha is.
4. OPPORTUNITIES — 3 to 5 concrete game concepts the developer could build \
NOW, each with: the trend it rides, target audience, core loop in 2 sentences, \
monetization plan (gamepasses/devproducts with rough Robux price points), \
scope estimate for a small team, and the window (how long before the trend is \
saturated).
5. RISKS — copyright/IP landmines (brainrot memes often use trademarked \
characters), moderation risk, and trend-death signals to watch.

Style: dense, specific, numbers over adjectives. Name actual games, actual \
memes, actual price points. Cite sources for anything pulled from the web. \
Output clean markdown with ## section headers (no top-level title; it will be \
embedded in a larger report)."""


def have_credentials() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))


def analyze(scan_payload: dict, verbose: bool = True) -> str:
    """Run the Claude analysis pass. Returns markdown."""
    client = anthropic.Anthropic()

    user_content = (
        "Here is today's structured Roblox market scan as JSON. Analyze it per "
        "your instructions, using web search to enrich and verify.\n\n```json\n"
        + json.dumps(scan_payload, ensure_ascii=False)
        + "\n```"
    )

    chunks: list[str] = []
    with client.messages.stream(
        model=config.MODEL,
        max_tokens=config.MAX_TOKENS,
        thinking={"type": "adaptive"},
        system=SYSTEM_PROMPT,
        tools=[{
            "type": "web_search_20260209",
            "name": "web_search",
            "max_uses": config.WEB_SEARCH_MAX_USES,
        }],
        messages=[{"role": "user", "content": user_content}],
    ) as stream:
        for event in stream:
            if event.type == "content_block_start":
                if event.content_block.type == "server_tool_use" and verbose:
                    print("  [analyst] searching the web...", file=sys.stderr)
            elif event.type == "content_block_delta" and event.delta.type == "text_delta":
                chunks.append(event.delta.text)
                if verbose:
                    print(event.delta.text, end="", flush=True, file=sys.stderr)
        final = stream.get_final_message()

    if verbose:
        print(file=sys.stderr)
        usage = final.usage
        print(
            f"  [analyst] tokens in={usage.input_tokens} out={usage.output_tokens}",
            file=sys.stderr,
        )
    return "".join(chunks).strip()
