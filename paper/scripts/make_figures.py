#!/usr/bin/env python3
"""Generate publication-grade vector figures (PDF for LaTeX, SVG for web)
for the MEMEBench IEEE COMPSAC 2027 working draft from live site data."""

from __future__ import annotations

import re
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
from matplotlib.lines import Line2D

ROOT = Path(__file__).resolve().parents[2]
SITE_INDEX = ROOT / "site" / "index.html"
SITE_PROGRESS = ROOT / "site" / "progress" / "index.html"
PDF_DIR = ROOT / "paper" / "figures"
SVG_DIR = ROOT / "site" / "papers" / "figures"
PDF_DIR.mkdir(parents=True, exist_ok=True)
SVG_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Helvetica", "Arial"],
    "font.size": 7.6,
    "axes.titlesize": 8.4,
    "axes.titleweight": "bold",
    "axes.labelsize": 7.6,
    "axes.labelweight": "bold",
    "xtick.labelsize": 7.0,
    "ytick.labelsize": 7.0,
    "legend.fontsize": 6.8,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#4A5568",
    "axes.linewidth": 0.8,
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "svg.fonttype": "none",
})

COLORS = {
    "navy": "#1B365D",
    "teal": "#008080",
    "orange": "#D55E00",
    "amber": "#D97706",
    "purple": "#6B4C9A",
    "blue": "#2563EB",
    "green": "#15803D",
    "red": "#B91C1C",
    "slate": "#475569",
}

MODEL_COLORS = {
    "GPT-6.3-Astra": "#1B365D",
    "GPT-6.2-Sol": "#008080",
    "GPT-6.1-Terra": "#6B4C9A",
    "GPT-6-Luna": "#D97706",
    "Step-5": "#D55E00",
}

HARNESS_MARKERS = {
    "Simple": "o",
    "Pi": "s",
    "Codex": "^",
}


def save_fig(fig: plt.Figure, stem: str) -> None:
    fig.savefig(PDF_DIR / f"{stem}.pdf", bbox_inches="tight", pad_inches=0.05)
    fig.savefig(SVG_DIR / f"{stem}.svg", bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)


def parse_leaderboard() -> list[dict]:
    text = SITE_INDEX.read_text(encoding="utf-8")
    rows = []
    for m in re.finditer(r"<article([^>]*)>([\s\S]*?)</article>", text):
        attr_str = m.group(1)
        attrs = dict(re.findall(r'data-([a-z0-9-]+)="([^"]*)"', attr_str))
        arm = attrs.get("arm", "")
        task = attrs.get("task", "ZeroShot")
        protocol = attrs.get("protocol", "v9-pilot")
        is_all_follow = not arm
        if is_all_follow:
            model = "All-follow"
            harness = task
        else:
            parts = arm.split("+")
            h_raw = parts[0]
            harness = {"simple-agent": "Simple", "pi-agent-session": "Pi", "codex-sdk": "Codex"}.get(h_raw, h_raw)
            m_raw = parts[1] if len(parts) > 1 else ""
            model = m_raw.replace("-Medium", "")
        rows.append({
            "arm": arm,
            "task": task,
            "protocol": protocol,
            "model": model,
            "harness": harness,
            "is_all_follow": is_all_follow,
            "copied": int(attrs["copied"]),
            "invested": float(attrs["invested"]),
            "pnl": float(attrs["pnl"]),
            "roi": float(attrs["roi"]) if attrs.get("roi", "") != "" else None,
            "time": float(attrs["time"]) if attrs.get("time", "") != "" else None,
            "cost": float(attrs["cost"]) if attrs.get("cost", "") != "" else None,
            "currency": attrs.get("currency", ""),
        })
    return rows


def parse_progress_cases() -> dict[str, list[int]]:
    text = SITE_PROGRESS.read_text(encoding="utf-8")
    cases = {}
    for m in re.finditer(r'aria-label="([A-Za-z]+) copied cases ([0-9, ]+)\."', text):
        name = m.group(1)
        nums = [int(x.strip()) for x in m.group(2).split(",") if x.strip()]
        cases[name] = nums
    return cases


def compute_pareto_min_x_max_y(pts: list[tuple[float, float]]) -> list[int]:
    order = sorted(range(len(pts)), key=lambda i: (pts[i][0], -pts[i][1]))
    frontier = []
    best_y = -float("inf")
    for idx in order:
        x, y = pts[idx]
        if y > best_y:
            frontier.append(idx)
            best_y = y
    return frontier


def make_fig1() -> None:
    fig, (axL, axR) = plt.subplots(
        1, 2, figsize=(7.16, 2.85), gridspec_kw={"width_ratios": [1.32, 1.0], "wspace": 0.28}
    )
    axL.set_xlim(0, 12.2)
    axL.set_ylim(0, 6.4)
    axL.axis("off")
    axL.set_title("(a) Agent Decision View (t < T_i) vs. Hidden Future", loc="left", pad=8)

    axL.add_patch(FancyBboxPatch((0.1, 0.25), 7.55, 5.65, boxstyle="round,pad=0.06,rounding_size=0.14",
                                 facecolor="#EFF6FF", edgecolor="#93C5FD", linewidth=0.9))
    axL.text(0.32, 5.55, "VISIBLE TO AGENT  (t < T_i)", fontsize=6.8, fontweight="bold", color=COLORS["navy"])

    axL.add_patch(FancyBboxPatch((8.05, 0.25), 4.05, 5.65, boxstyle="round,pad=0.06,rounding_size=0.14",
                                 facecolor="#FEF2F2", edgecolor="#FCA5A5", linewidth=0.9, linestyle="--"))
    axL.text(8.25, 5.55, "HIDDEN (t >= T_i)", fontsize=6.6, fontweight="bold", color=COLORS["red"])

    pillars = [
        (4.00, "1. Coin Evidence", "Market, bonding curve,\ncomment-bot & rug flags", "#DBEAFE", COLORS["navy"]),
        (2.35, "2. Wallet Evidence", "Prior win rate, realized\nP&L & holding patterns", "#CCFBF1", COLORS["teal"]),
        (0.70, "3. Timing Evidence", "1st-buy trigger ($100),\nlaunch age & trade flow", "#FEF3C7", COLORS["amber"]),
    ]
    for y, title, body, fc, ec in pillars:
        axL.add_patch(FancyBboxPatch((0.32, y), 4.35, 1.25, boxstyle="round,pad=0.05,rounding_size=0.10",
                                     facecolor=fc, edgecolor=ec, linewidth=0.85))
        axL.text(0.48, y + 0.90, title, fontsize=6.8, fontweight="bold", color=ec)
        axL.text(0.48, y + 0.20, body, fontsize=6.0, color="#1E293B", linespacing=1.22)
        axL.annotate("", xy=(5.25, 3.0), xytext=(4.72, y + 0.62),
                     arrowprops=dict(arrowstyle="-|>", color=COLORS["slate"], lw=0.8, shrinkA=0, shrinkB=2))

    axL.add_patch(FancyBboxPatch((5.28, 2.00), 2.15, 2.00, boxstyle="round,pad=0.05,rounding_size=0.14",
                                 facecolor="white", edgecolor=COLORS["navy"], linewidth=1.15))
    axL.text(6.35, 3.55, "LLM Agent", fontsize=7.0, fontweight="bold", ha="center", color=COLORS["navy"])
    axL.text(6.35, 2.95, "MCP Tools\n(t < T_i)", fontsize=6.0, ha="center", color=COLORS["slate"])
    axL.text(6.35, 2.28, "F_i in {0, 1}", fontsize=6.4, fontweight="bold", ha="center",
             color=COLORS["orange"], bbox=dict(boxstyle="round,pad=0.15", fc="#FFF7ED", ec=COLORS["orange"], lw=0.7))

    axL.plot([7.85, 7.85], [0.15, 6.02], color=COLORS["red"], lw=1.5, ls="--")
    axL.text(7.85, 6.10, "Cutoff T_i", fontsize=6.6, fontweight="bold", ha="center", color=COLORS["red"])

    future_boxes = [
        (4.00, "Add-on Buy", "Wallet buys +$500\n(Follower: +$5.00)"),
        (2.35, "Exit / Sale", "Wallet sells all $660\n(Follower: +$6.60)"),
        (0.70, "Replay Score", "Capital C_i = $6.00\nP&L +$0.60 (+10%)"),
    ]
    for y, title, body in future_boxes:
        axL.add_patch(FancyBboxPatch((8.28, y), 3.60, 1.25, boxstyle="round,pad=0.05,rounding_size=0.10",
                                     facecolor="white", edgecolor="#F87171", linewidth=0.85))
        axL.text(8.44, y + 0.90, title, fontsize=6.7, fontweight="bold", color=COLORS["red"])
        axL.text(8.44, y + 0.20, body, fontsize=6.0, color="#334155", linespacing=1.22)

    steps = [0, 1, 2, 3]
    labels = ["Before\nT_i", "1st Buy\n(-$100)", "Add-on\n(-$500)", "Sell All\n(+$660)"]
    cum_invested = [0.0, 1.0, 6.0, 6.0]
    net_cash = [0.0, -1.0, -6.0, 0.6]

    axR.axhline(0, color="#64748B", lw=0.8)
    axR.step(steps, net_cash, where="post", color=COLORS["navy"], lw=1.9, label="Net Cash Flow ($)")
    axR.fill_between(steps, 0, net_cash, step="post", where=[v <= 0 for v in net_cash], color="#FCA5A5", alpha=0.30)
    axR.fill_between(steps, 0, net_cash, step="post", where=[v >= 0 for v in net_cash], color="#86EFAC", alpha=0.45)
    axR.plot(steps, cum_invested, color=COLORS["teal"], lw=1.35, ls="--", marker="o", ms=4.0,
             label="Cumulative Capital C_i ($)")
    axR.plot(steps, net_cash, "o", color=COLORS["navy"], ms=4.2)

    axR.annotate("Entry $1.00\n(1% of $100)", xy=(1, -1.0), xytext=(0.05, -4.3),
                 fontsize=6.2, color=COLORS["navy"],
                 arrowprops=dict(arrowstyle="->", color=COLORS["navy"], lw=0.7))
    axR.annotate("Uncapped add-on\nC_i = $6.00", xy=(2, 6.0), xytext=(0.08, 4.9),
                 fontsize=6.2, color=COLORS["teal"], fontweight="bold",
                 arrowprops=dict(arrowstyle="->", color=COLORS["teal"], lw=0.7))
    axR.annotate("Realized P&L\n+$0.60 (+10% ROI)", xy=(3, 0.6), xytext=(1.42, 2.35),
                 fontsize=6.3, fontweight="bold", color=COLORS["green"],
                 bbox=dict(boxstyle="round,pad=0.20", fc="#F0FDF4", ec=COLORS["green"], lw=0.7),
                 arrowprops=dict(arrowstyle="->", color=COLORS["green"], lw=0.75))

    axR.set_xticks(steps)
    axR.set_xticklabels(labels)
    axR.set_ylim(-6.9, 7.6)
    axR.set_ylabel("Follower USD (1% Scale)")
    axR.set_title("(b) Natural-Copy Replay Cash Flows", loc="left", pad=8)
    axR.grid(axis="y", linestyle=":", alpha=0.55)
    axR.legend(loc="lower center", bbox_to_anchor=(0.48, -0.34), ncol=2, frameon=True,
               facecolor="white", edgecolor="#CBD5E1", fontsize=6.4, handletextpad=0.4, columnspacing=0.8)
    save_fig(fig, "fig1_decision_replay")


def make_fig2() -> None:
    fig, ax = plt.subplots(figsize=(7.16, 2.85))
    ax.set_xlim(0, 15.2)
    ax.set_ylim(0, 6.0)
    ax.axis("off")

    # Lane A: ZeroShot
    ax.add_patch(FancyBboxPatch((0.1, 3.25), 10.25, 2.55, boxstyle="round,pad=0.06,rounding_size=0.14",
                                facecolor="#F8FAFC", edgecolor=COLORS["navy"], linewidth=1.0))
    ax.text(0.32, 5.42, "Protocol A: ZeroShot  (Independent Trials, 5 min/signal)",
            fontsize=6.9, fontweight="bold", color=COLORS["navy"])

    for idx, (x, lbl, tlbl) in enumerate([(0.35, "Signal 1", "t < T_1"), (3.70, "Signal 2", "t < T_2"), (7.25, "Signal N", "t < T_N")]):
        ax.add_patch(FancyBboxPatch((x, 3.52), 2.85, 1.62, boxstyle="round,pad=0.05,rounding_size=0.1",
                                    facecolor="white", edgecolor="#60A5FA", linewidth=0.9))
        ax.text(x + 1.42, 4.78, f"{lbl} (Fresh Agent)", fontsize=6.0, fontweight="bold", ha="center", color=COLORS["navy"])
        ax.text(x + 1.42, 4.28, f"MCP cutoff: {tlbl}", fontsize=6.2, ha="center", color=COLORS["slate"])
        sub = str(idx + 1) if idx < 2 else "N"
        ax.text(x + 1.42, 3.76, f"Output: F_{sub} in {{0,1}}", fontsize=6.2, ha="center", color=COLORS["orange"], fontweight="bold")
    ax.text(3.45, 4.32, "||", fontsize=8.0, ha="center", color=COLORS["slate"], fontweight="bold")
    ax.text(6.90, 4.32, "...", fontsize=10, ha="center", color=COLORS["slate"], fontweight="bold")

    # Lane B: Modeling
    ax.add_patch(FancyBboxPatch((0.1, 0.20), 10.25, 2.75, boxstyle="round,pad=0.06,rounding_size=0.14",
                                facecolor="#F0FDFA", edgecolor=COLORS["teal"], linewidth=1.0))
    ax.text(0.32, 2.60, "Protocol B: Modeling  (Fit <= 30m, Live 30N s)",
            fontsize=6.9, fontweight="bold", color=COLORS["teal"])

    ax.add_patch(FancyBboxPatch((0.35, 0.48), 3.05, 1.82, boxstyle="round,pad=0.05,rounding_size=0.1",
                                facecolor="#CCFBF1", edgecolor=COLORS["teal"], linewidth=0.9))
    ax.text(1.88, 1.94, "Phase 1: Hist. Fit", fontsize=6.0, fontweight="bold", ha="center", color=COLORS["teal"])
    ax.text(1.88, 1.28, "Fit / calibrate policy on\nhistorical split  t < T_fit", fontsize=6.0, ha="center", color="#1E293B", linespacing=1.22)
    ax.text(1.88, 0.72, "Budget: <= 1,800 s", fontsize=6.0, ha="center", color=COLORS["slate"])

    ax.annotate("", xy=(3.82, 1.38), xytext=(3.44, 1.38),
                arrowprops=dict(arrowstyle="-|>", color=COLORS["teal"], lw=1.15))

    ax.add_patch(FancyBboxPatch((3.85, 0.48), 6.25, 1.82, boxstyle="round,pad=0.05,rounding_size=0.1",
                                facecolor="white", edgecolor=COLORS["teal"], linewidth=0.9))
    ax.text(6.98, 1.96, "Phase 2: As-Of Live Stream (Persistent Agent)",
            fontsize=6.0, fontweight="bold", ha="center", color=COLORS["teal"])
    for x, lbl in [(4.10, "T_1 -> F_1"), (6.05, "T_2 -> F_2"), (8.25, "T_N -> F_N")]:
        ax.add_patch(FancyBboxPatch((x, 0.72), 1.60, 0.90, boxstyle="round,pad=0.04,rounding_size=0.08",
                                    facecolor="#ECFEFF", edgecolor="#0891B2", linewidth=0.8))
        ax.text(x + 0.80, 1.17, lbl, fontsize=6.5, fontweight="bold", ha="center", va="center", color="#0F172A")
    ax.annotate("", xy=(6.00, 1.17), xytext=(5.74, 1.17), arrowprops=dict(arrowstyle="-|>", color="#0891B2", lw=0.9))
    ax.text(7.95, 1.17, "...", fontsize=9.0, ha="center", va="center", color="#0891B2", fontweight="bold")

    # Right panel: Protocol Validity
    ax.add_patch(FancyBboxPatch((10.85, 0.20), 4.25, 5.60, boxstyle="round,pad=0.06,rounding_size=0.14",
                                facecolor="#FFF7ED", edgecolor=COLORS["orange"], linewidth=1.05))
    ax.text(12.98, 5.56, "Protocol Validity &\nIsolation Boundary", fontsize=7.2, fontweight="bold",
            ha="center", va="top", color=COLORS["orange"], linespacing=1.18)

    boxes_r = [
        (3.52, "Evaluator-Owned MCP", "Read-only historical store;\nenforces t < T_i on every call", "#FFEDD5", COLORS["orange"]),
        (1.98, "No-Leakage Semantics", "As-of graduation flags,\nstrict reply_ts < T_i,\nno outcome columns", "white", "#FB923C"),
        (0.42, "Independent Replay", "Scorer replays future trades\nafter agent stops; reports\nC, P&L, ROI, Cost, Time", "#DCFCE7", COLORS["green"]),
    ]
    for y, title, body, fc, ec in boxes_r:
        ax.add_patch(FancyBboxPatch((11.10, y), 3.75, 1.32, boxstyle="round,pad=0.05,rounding_size=0.1",
                                    facecolor=fc, edgecolor=ec, linewidth=0.85))
        ax.text(12.98, y + 1.04, title, fontsize=6.5, fontweight="bold", ha="center", color=ec)
        ax.text(12.98, y + 0.14, body, fontsize=5.85, ha="center", va="bottom", color="#1E293B", linespacing=1.18)

    ax.annotate("", xy=(10.80, 4.50), xytext=(10.40, 4.50),
                arrowprops=dict(arrowstyle="<->", color=COLORS["navy"], lw=1.1))
    ax.annotate("", xy=(10.80, 1.55), xytext=(10.40, 1.55),
                arrowprops=dict(arrowstyle="<->", color=COLORS["teal"], lw=1.1))
    save_fig(fig, "fig2_protocols_isolation")


def make_fig3(rows: list[dict]) -> None:
    zs_v9 = [r for r in rows if not r["is_all_follow"] and r["task"] == "ZeroShot" and r["protocol"] != "harbor-relay"]
    zs_relay = [r for r in rows if not r["is_all_follow"] and r["protocol"] == "harbor-relay"]
    mod_v6 = [r for r in rows if not r["is_all_follow"] and r["task"] == "Modeling"]
    af_zs = [r for r in rows if r["is_all_follow"] and r["task"] == "ZeroShot"][0]
    af_mod = [r for r in rows if r["is_all_follow"] and r["task"] == "Modeling"][0]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.16, 3.25), gridspec_kw={"wspace": 0.25})

    x_ray = np.linspace(0, 430, 200)
    for roi_pct, lbl_x, lbl_y in [(20, 152, 32.5), (10, 305, 32.0)]:
        ax1.plot(x_ray, x_ray * (roi_pct / 100.0), color="#CBD5E1", lw=0.75, ls=":", zorder=1)
        ax1.text(lbl_x, lbl_y, f"{roi_pct}% ROI", fontsize=6.1, color="#64748B")
    ax1.axhline(0, color="#64748B", lw=0.8, zorder=1)
    ax1.axhline(af_zs["pnl"], color="#94A3B8", lw=0.9, ls="--", zorder=1)

    for r in zs_v9:
        ax1.scatter(r["invested"], r["pnl"], c=MODEL_COLORS.get(r["model"], "#333"),
                    marker=HARNESS_MARKERS.get(r["harness"], "o"), s=46, edgecolors="white", linewidths=0.6, zorder=4)
    for r in zs_relay:
        ax1.scatter(r["invested"], r["pnl"], facecolors="none", edgecolors=MODEL_COLORS.get(r["model"], "#D97706"),
                    marker=HARNESS_MARKERS.get(r["harness"], "o"), s=48, linewidths=1.2, zorder=3)
    for r in mod_v6:
        ax1.scatter(r["invested"], r["pnl"], c="#0F172A", marker="D", s=38, zorder=5)
    ax1.scatter(af_zs["invested"], af_zs["pnl"], c="#475569", marker="*", s=95, zorder=5)
    ax1.scatter(af_mod["invested"], af_mod["pnl"], c=COLORS["teal"], marker="*", s=95, zorder=5)

    pts_a = [(r["invested"], r["pnl"]) for r in zs_v9]
    pf_idx = compute_pareto_min_x_max_y(pts_a)
    ax1.plot([pts_a[i][0] for i in pf_idx], [pts_a[i][1] for i in pf_idx],
             color=COLORS["navy"], lw=1.25, alpha=0.65, zorder=2)

    ann_a = [
        ("Simple+Step-5\n(175.5% ROI)", (8.0, 14.04), (4, 24.5)),
        ("Codex+Terra", (77.57, 20.02), (10, 39.0)),
        ("Pi+Astra", (131.36, 27.61), (86, 46.5)),
        ("Codex+Step-5", (153.26, 29.66), (185, 41.0)),
        ("ZeroShot\nAll-follow", (af_zs["invested"], af_zs["pnl"]), (318, 11.5)),
        ("Modeling\nAll-follow", (af_mod["invested"], af_mod["pnl"]), (238, 50.5)),
        ("Luna Relay\n(77-109 cp)", (211.11, 21.83), (222, 6.0)),
        ("Mod v6 Luna (0 cp)", (0.0, 0.0), (14, -10.5)),
    ]
    for txt, xy, xytext in ann_a:
        ax1.annotate(txt, xy=xy, xytext=xytext, fontsize=6.0, color="#1E293B",
                     arrowprops=dict(arrowstyle="-", color="#94A3B8", lw=0.65))

    ax1.set_xlim(-15, 430)
    ax1.set_ylim(-14, 58)
    ax1.set_xlabel("Capital Deployed C (USD)")
    ax1.set_ylabel("Realized P&L (USD)")
    ax1.set_title("(a) Realized P&L vs. Capital Deployed", loc="left", pad=6)
    ax1.grid(True, linestyle=":", alpha=0.45)

    ax2.axhline(0, color="#64748B", lw=0.8, zorder=1)
    ax2.axhline(af_zs["pnl"], color="#94A3B8", lw=0.9, ls="--", zorder=1)
    ax2.text(62.5, af_zs["pnl"] + 0.9, "ZeroShot All-follow (+$29.17)", fontsize=6.0, ha="right", color="#64748B")

    for r in zs_v9:
        ax2.scatter(r["time"], r["pnl"], c=MODEL_COLORS.get(r["model"], "#333"),
                    marker=HARNESS_MARKERS.get(r["harness"], "o"), s=46, edgecolors="white", linewidths=0.6, zorder=4)
    for r in zs_relay:
        ax2.scatter(r["time"], r["pnl"], facecolors="none", edgecolors=MODEL_COLORS.get(r["model"], "#D97706"),
                    marker=HARNESS_MARKERS.get(r["harness"], "o"), s=48, linewidths=1.2, zorder=3)
    for r in mod_v6:
        ax2.scatter(r["time"], r["pnl"], c="#0F172A", marker="D", s=38, zorder=5)

    pts_b = [(r["time"], r["pnl"]) for r in zs_v9]
    pf_b = compute_pareto_min_x_max_y(pts_b)
    ax2.plot([pts_b[i][0] for i in pf_b], [pts_b[i][1] for i in pf_b],
             color=COLORS["navy"], lw=1.25, alpha=0.65, zorder=2)

    ann_b = [
        ("Pi+Terra\n(19.0 s)", (18.99, 6.34), (4.5, 11.5)),
        ("Codex+Terra\n(27.6 s)", (27.58, 20.02), (7.5, 22.0)),
        ("Pi+Astra\n(33.0 s)", (33.01, 27.61), (13.0, 31.8)),
        ("Codex+Step-5\n(43.6 s)", (43.55, 29.66), (43.0, 32.8)),
        ("Simple+Astra", (59.60, 20.92), (46.5, 24.5)),
        ("Codex+Luna", (35.85, -4.49), (39.5, -8.5)),
        ("Mod v6 (3.4 s)", (3.39, 0.0), (5.5, -7.8)),
    ]
    for txt, xy, xytext in ann_b:
        ax2.annotate(txt, xy=xy, xytext=xytext, fontsize=6.0, color="#1E293B",
                     arrowprops=dict(arrowstyle="-", color="#94A3B8", lw=0.65))

    ax2.set_xlim(0, 64)
    ax2.set_ylim(-10, 36.5)
    ax2.set_xlabel("Mean Decision Time (s / signal)")
    ax2.set_ylabel("Realized P&L (USD)")
    ax2.set_title("(b) Realized P&L vs. Decision Latency", loc="left", pad=6)
    ax2.grid(True, linestyle=":", alpha=0.45)

    handles = [
        Line2D([0], [0], marker="o", color="w", markerfacecolor=MODEL_COLORS["GPT-6.3-Astra"], ms=5.5, label="GPT-6.3 Astra"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor=MODEL_COLORS["GPT-6.2-Sol"], ms=5.5, label="GPT-6.2 Sol"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor=MODEL_COLORS["GPT-6.1-Terra"], ms=5.5, label="GPT-6.1 Terra"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor=MODEL_COLORS["GPT-6-Luna"], ms=5.5, label="GPT-6 Luna"),
        Line2D([0], [0], marker="o", color="w", markerfacecolor=MODEL_COLORS["Step-5"], ms=5.5, label="Step-5"),
        Line2D([0], [0], marker="o", color="#475569", linestyle="None", ms=5.2, label="Simple"),
        Line2D([0], [0], marker="s", color="#475569", linestyle="None", ms=5.2, label="Pi"),
        Line2D([0], [0], marker="^", color="#475569", linestyle="None", ms=5.5, label="Codex"),
        Line2D([0], [0], marker="o", color="w", markeredgecolor=MODEL_COLORS["GPT-6-Luna"], markeredgewidth=1.2, ms=5.5, label="Harbor-Relay (hist.)"),
        Line2D([0], [0], marker="D", color="#0F172A", linestyle="None", ms=4.8, label="Modeling v6"),
        Line2D([0], [0], marker="*", color="#475569", linestyle="None", ms=7.0, label="All-follow ref."),
    ]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, -0.14),
               ncol=6, frameon=True, facecolor="white", edgecolor="#CBD5E1", columnspacing=0.9, handletextpad=0.35)
    save_fig(fig, "fig3_leaderboard_pareto")


def make_fig4() -> None:
    conds = ["Derived\nfinance", "Basic\nmetadata", "Name &\nsymbol", "Reply\ndata"]
    f2s = [-18, -16, -11, -11]
    s2f = [2, 11, 10, 21]
    rates = [1.0, 6.5, 8.5, 14.0]
    deltas = [-8.0, -2.5, -0.5, +5.0]

    pnl_labels = ["Full\nevidence", "No reply\ndata", "No basic\nmetadata", "No derived\nfinance", "No name\n& symbol"]
    pnls = [2.16, 2.86, 1.86, -0.28, -1.15]
    rois = ["+4.1%", "+3.2%", "+9.4%", "-5.1%", "-2.2%"]
    caps = ["$53.1", "$88.5", "$19.7", "$5.5", "$53.5"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.16, 2.75), gridspec_kw={"width_ratios": [1.22, 1.0], "wspace": 0.30})

    y = np.arange(len(conds))
    ax1.barh(y, f2s, height=0.52, color=COLORS["orange"], alpha=0.88, label="Follow -> Skip (dropped)")
    ax1.barh(y, s2f, height=0.52, color=COLORS["teal"], alpha=0.88, label="Skip -> Follow (added)")
    ax1.axvline(0, color="#334155", lw=0.9)

    for i in range(len(conds)):
        ax1.text(f2s[i] - 0.8, y[i], f"{abs(f2s[i])}", va="center", ha="right", fontsize=6.8, fontweight="bold", color=COLORS["orange"])
        ax1.text(s2f[i] + 0.8, y[i], f"{s2f[i]}", va="center", ha="left", fontsize=6.8, fontweight="bold", color=COLORS["teal"])
        sign = "+" if deltas[i] > 0 else ""
        sig_star = "*" if i == 0 else ""
        ax1.text(28.0, y[i], f"{rates[i]:.1f}% ({sign}{deltas[i]:.1f} pp{sig_star})",
                 va="center", ha="left", fontsize=6.4, color="#1E293B", fontweight="bold" if i == 0 else "normal")

    ax1.set_yticks(y)
    ax1.set_yticklabels(conds)
    ax1.set_xlim(-24, 49)
    ax1.set_ylim(-0.6, 3.65)
    ax1.set_xlabel("Decisions Flipped vs. Full Evidence (N = 200)")
    ax1.set_title("(a) Decision Churn (Full = 9.0%)", loc="left", pad=8)
    ax1.text(28.0, 3.45, "Follow rate (delta)", fontsize=6.3, fontweight="bold", color=COLORS["slate"])
    ax1.grid(axis="x", linestyle=":", alpha=0.5)
    ax1.legend(loc="lower center", bbox_to_anchor=(0.45, -0.36), ncol=2, frameon=True,
               facecolor="white", edgecolor="#CBD5E1", fontsize=6.4)

    x2 = np.arange(len(pnl_labels))
    bar_colors = [COLORS["navy"] if i == 0 else (COLORS["green"] if v > 0 else COLORS["red"]) for i, v in enumerate(pnls)]
    ax2.bar(x2, pnls, width=0.54, color=bar_colors, alpha=0.88, edgecolor="white", lw=0.6)
    ax2.axhline(0, color="#334155", lw=0.85)
    for i, (v, r_txt, c_txt) in enumerate(zip(pnls, rois, caps)):
        va = "bottom" if v >= 0 else "top"
        dy = 0.14 if v >= 0 else -0.14
        sign = "+" if v > 0 else "-"
        ax2.text(x2[i], v + dy, f"{sign}${abs(v):.2f}\n({r_txt})",
                 ha="center", va=va, fontsize=6.2, fontweight="bold", color="#1E293B", linespacing=1.15)
        ax2.text(x2[i], -2.35, f"C={c_txt}", ha="center", va="bottom", fontsize=5.8, color=COLORS["slate"])

    ax2.set_xticks(x2)
    ax2.set_xticklabels(pnl_labels, fontsize=6.6)
    ax2.set_ylim(-2.50, 4.10)
    ax2.set_ylabel("Realized P&L (USD)")
    ax2.set_title("(b) Economic Impact of Masking", loc="left", pad=8)
    ax2.grid(axis="y", linestyle=":", alpha=0.5)
    save_fig(fig, "fig4_q1_evidence_ablation")


def make_fig5(cases: dict[str, list[int]]) -> None:
    q2_sets = {
        "Simple\n(18, +$2.16)": set(cases["Simple"]),
        "Pi\n(4, +$0.31)": set(cases["Pi"]),
        "Codex\n(6, -$4.49)": set(cases["Codex"]),
    }
    q2_union = sorted(set().union(*q2_sets.values()))
    q2_skips = 200 - len(q2_union)

    q3_sets = {
        "Luna\n(18, +$2.16)": set(cases["Luna"]),
        "Sol\n(27, +$0.63)": set(cases["Sol"]),
        "Astra\n(42, +$20.92)": set(cases["Astra"]),
    }
    q3_union = sorted(set().union(*q3_sets.values()))
    q3_skips = 200 - len(q3_union)

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(7.16, 2.55), gridspec_kw={"width_ratios": [1.0, 1.38], "wspace": 0.34}
    )

    q2_names = list(q2_sets.keys())
    for r_idx, name in enumerate(q2_names):
        s = q2_sets[name]
        for c_idx, cid in enumerate(q2_union):
            if cid in s:
                shared = sum(cid in other for other in q2_sets.values())
                col = COLORS["navy"] if shared >= 2 else COLORS["orange"]
                ax1.add_patch(Rectangle((c_idx - 0.42, r_idx - 0.34), 0.84, 0.68, facecolor=col, edgecolor="white", lw=0.4))
            else:
                ax1.add_patch(Rectangle((c_idx - 0.42, r_idx - 0.34), 0.84, 0.68, facecolor="#F1F5F9", edgecolor="#E2E8F0", lw=0.3))

    ax1.set_xlim(-0.6, len(q2_union) - 0.4)
    ax1.set_ylim(-0.6, len(q2_names) - 0.4)
    ax1.invert_yaxis()
    ax1.set_yticks(range(len(q2_names)))
    ax1.set_yticklabels(q2_names, fontsize=6.8)
    tick_step = max(1, len(q2_union) // 5)
    ax1.set_xticks(range(0, len(q2_union), tick_step))
    ax1.set_xticklabels([str(q2_union[i]) for i in range(0, len(q2_union), tick_step)], fontsize=6.4)
    ax1.set_xlabel(f"Copied Case Index ({len(q2_union)} active; {q2_skips} skips)")
    ax1.set_title("(a) RQ2: Harness Divergence (Luna)", loc="left", pad=14)
    ax1.text(0.0, 1.03, "24/26 copied trades are solo picks (0 shared by all 3)",
             transform=ax1.transAxes, fontsize=6.3, fontweight="bold", color=COLORS["orange"])

    q3_names = list(q3_sets.keys())
    for r_idx, name in enumerate(q3_names):
        s = q3_sets[name]
        for c_idx, cid in enumerate(q3_union):
            if cid in s:
                shared = sum(cid in other for other in q3_sets.values())
                col = COLORS["navy"] if shared == 3 else (COLORS["teal"] if shared == 2 else COLORS["amber"])
                ax2.add_patch(Rectangle((c_idx - 0.42, r_idx - 0.34), 0.84, 0.68, facecolor=col, edgecolor="white", lw=0.25))
            else:
                ax2.add_patch(Rectangle((c_idx - 0.42, r_idx - 0.34), 0.84, 0.68, facecolor="#F1F5F9", edgecolor="#E2E8F0", lw=0.2))

    ax2.set_xlim(-0.6, len(q3_union) - 0.4)
    ax2.set_ylim(-0.6, len(q3_names) - 0.4)
    ax2.invert_yaxis()
    ax2.set_yticks(range(len(q3_names)))
    ax2.set_yticklabels(q3_names, fontsize=6.8)
    tick_step3 = max(1, len(q3_union) // 7)
    ax2.set_xticks(range(0, len(q3_union), tick_step3))
    ax2.set_xticklabels([str(q3_union[i]) for i in range(0, len(q3_union), tick_step3)], fontsize=6.4)
    ax2.set_xlabel(f"Copied Case Index ({len(q3_union)} active; {q3_skips} skips)")
    ax2.set_title("(b) RQ3: Model Overlap (Simple)", loc="left", pad=14)
    ax2.text(0.0, 1.03, "Sol subset of Astra (25/27); Astra +$18.77 in 2 tail trades",
             transform=ax2.transAxes, fontsize=6.3, fontweight="bold", color=COLORS["navy"])

    leg_handles = [
        Rectangle((0, 0), 1, 1, fc=COLORS["orange"], label="Solo pick (RQ2)"),
        Rectangle((0, 0), 1, 1, fc=COLORS["amber"], label="1 model (RQ3)"),
        Rectangle((0, 0), 1, 1, fc=COLORS["teal"], label="2 models"),
        Rectangle((0, 0), 1, 1, fc=COLORS["navy"], label="Shared (>=2 RQ2 / all 3 RQ3)"),
        Rectangle((0, 0), 1, 1, fc="#F1F5F9", ec="#CBD5E1", label="Skipped"),
    ]
    fig.legend(handles=leg_handles, loc="lower center", bbox_to_anchor=(0.5, -0.17),
               ncol=5, frameon=True, facecolor="white", edgecolor="#CBD5E1", fontsize=6.4)
    save_fig(fig, "fig5_q2_q3_agreement")


def main() -> None:
    rows = parse_leaderboard()
    cases = parse_progress_cases()
    print(f"Parsed {len(rows)} leaderboard entries and {len(cases)} progress case lists.")
    make_fig1()
    make_fig2()
    make_fig3(rows)
    make_fig4()
    make_fig5(cases)
    print("Generated 5 vector PDFs and 5 SVGs.")


if __name__ == "__main__":
    main()
