"""Assemble the final markdown intelligence report."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from roagent import config, revenue


def build_report(scan: dict, ai_analysis: str | None) -> str:
    lines: list[str] = []
    date = scan["scanned_at_utc"][:10]
    lines.append(f"# Roblox Market Intelligence — {date}")
    lines.append("")
    lines.append(f"*Scanned sorts: {', '.join(scan['sorts_scanned'])} · "
                 f"{len(scan['games'])} unique games · {scan['scanned_at_utc']}*")
    lines.append("")

    # --- Top games table ---
    lines.append("## Chart snapshot (top 25 by concurrent players)")
    lines.append("")
    lines.append("| Game | CCU | Est. revenue* | Rating | Visits | Age | Sorts |")
    lines.append("|---|---:|---|---:|---:|---|---|")
    for g in scan["games"][:25]:
        up, down = g.get("upvotes") or 0, g.get("downvotes") or 0
        rating = f"{up / (up + down) * 100:.0f}%" if (up + down) else "—"
        visits = _human(g.get("visits") or 0)
        age = _age(g.get("created"))
        sorts = ", ".join(s.replace("top-", "").replace("-", " ") for s in g["sorts"])
        band = revenue.fmt_usd_band(g["revenue_estimate"])
        lines.append(
            f"| {_esc(g['name'])} | {_human(g['ccu'])} | {band} | {rating} "
            f"| {visits} | {age} | {sorts} |"
        )
    lines.append("")
    lines.append("\\*Heuristic developer take-home band (see assumptions at bottom), "
                 "not reported revenue.")
    lines.append("")

    # --- Velocity ---
    vel = scan["velocity"]
    lines.append("## Velocity vs previous scan")
    lines.append("")
    if not vel["has_history"]:
        lines.append("*First recorded scan — growth deltas will appear from the next run.*")
    else:
        lines.append(f"*Previous scan was {vel['hours_since_previous_scan']}h ago.*")
        lines.append("")
        if vel["risers"]:
            lines.append("**Fastest risers (CCU):**")
            lines.append("")
            for r in vel["risers"][:10]:
                lines.append(f"- {_esc(r['name'])}: {_human(r['ccu'])} CCU "
                             f"(+{r['ccu_pct']}%, +{_human(r['ccu_delta'])})")
            lines.append("")
        if vel["new_chart_entrants"]:
            lines.append("**New chart entrants:**")
            lines.append("")
            for n in vel["new_chart_entrants"][:10]:
                lines.append(f"- {_esc(n['name'])} ({_human(n['ccu'])} CCU)")
    lines.append("")

    # --- Keyword momentum ---
    kw = scan.get("title_keyword_momentum") or []
    if kw:
        lines.append("## Title keyword momentum")
        lines.append("")
        lines.append(", ".join(f"**{w}** ({c})" for w, c in kw[:20]))
        lines.append("")

    # --- AI analysis ---
    if ai_analysis:
        lines.append("---")
        lines.append("")
        lines.append("# AI Analyst Report")
        lines.append("")
        lines.append(ai_analysis)
        lines.append("")
    else:
        lines.append("> ⚠️ AI analysis skipped (no Anthropic credentials found — "
                     "set `ANTHROPIC_API_KEY` to enable trend clustering, third-party "
                     "revenue cross-checks and opportunity generation).")
        lines.append("")

    # --- Assumptions ---
    a = scan["assumptions"]
    lines.append("---")
    lines.append("")
    lines.append("### Revenue estimation assumptions")
    lines.append("")
    lines.append(f"- DAU ≈ CCU × {a['ccu_to_dau_multiplier'][0]}–{a['ccu_to_dau_multiplier'][1]}")
    for tier, (lo, hi) in a["arpdau_usd_bands"].items():
        lines.append(f"- ARPDAU ({tier} monetization): ${lo:.3f}–${hi:.3f}")
    lines.append(f"- {a['note']}")
    lines.append("")
    return "\n".join(lines)


def write_report(content: str) -> Path:
    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    path = config.REPORTS_DIR / f"{stamp}.md"
    path.write_text(content, encoding="utf-8")
    return path


def _human(n: int) -> str:
    if n >= 1_000_000_000:
        return f"{n / 1_000_000_000:.1f}B"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.0f}K"
    return str(n)


def _age(created: str | None) -> str:
    if not created:
        return "—"
    try:
        dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
        days = (datetime.now(dt.tzinfo) - dt).days
    except ValueError:
        return "—"
    if days < 60:
        return f"{days}d"
    if days < 730:
        return f"{days // 30}mo"
    return f"{days // 365}y"


def _esc(s: str) -> str:
    return s.replace("|", "\\|")
