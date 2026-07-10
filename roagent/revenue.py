"""Revenue estimation heuristics.

Roblox does not publish per-game revenue, so these are transparent estimates:

  DAU        ~= CCU x 15-25          (community-standard multiplier)
  monthly $  ~= DAU x ARPDAU x 30    (ARPDAU band chosen by monetization depth)

ARPDAU bands are developer take-home (DevEx-rate) figures. Every report
carries these assumptions so the numbers can never be mistaken for facts.
Third-party trackers (RoMonitor etc.) are layered on top by the AI analyst.
"""

from __future__ import annotations

from roagent import config


def classify_monetization(gamepass_count: int, avg_pass_price: float | None) -> str:
    """Bucket a game's monetization depth from its gamepass footprint."""
    if gamepass_count == 0:
        return "light"
    if gamepass_count >= 10 or (avg_pass_price or 0) >= 400:
        return "heavy"
    return "medium"


def estimate_monthly_revenue_usd(ccu: int, monetization: str) -> dict:
    """Return a low/high monthly developer-revenue band in USD."""
    arp_low, arp_high = config.ARPDAU_USD[monetization]
    dau_low = ccu * config.CCU_TO_DAU_LOW
    dau_high = ccu * config.CCU_TO_DAU_HIGH
    return {
        "monetization_tier": monetization,
        "est_dau_range": [dau_low, dau_high],
        "est_monthly_usd_low": round(dau_low * arp_low * 30),
        "est_monthly_usd_high": round(dau_high * arp_high * 30),
    }


def fmt_usd_band(est: dict) -> str:
    lo, hi = est["est_monthly_usd_low"], est["est_monthly_usd_high"]
    return f"${_human(lo)}–${_human(hi)}/mo"


def _human(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.0f}K"
    return str(n)
