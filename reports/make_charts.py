"""Render README charts from the marts (static PNGs in docs/).

Usage: python reports/make_charts.py   (reads WAREHOUSE_* env vars)
A chart whose mart is empty (e.g. FRED not loaded yet) is skipped with a note.
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import psycopg  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ingestion.config import warehouse_dsn  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "docs"
# Categorical slots in fixed order (validated default palette), never cycled.
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"]
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"


def style(ax, title, ylabel):
    ax.set_title(title, loc="left", fontsize=13, color=TEXT, pad=12)
    ax.set_ylabel(ylabel, color=TEXT2)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=TEXT2)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def query(conn, sql):
    return conn.execute(sql).fetchall()


def chart_material_index(conn):
    rows = query(conn, """
        select series_id, series_name, observation_month, value_rebased
        from marts.fct_material_index_monthly order by series_id, observation_month""")
    if not rows:
        return "fct_material_index_monthly is empty"
    series = {}
    for sid, name, month, val in rows:
        series.setdefault((sid, name), ([], []))
        series[(sid, name)][0].append(month)
        series[(sid, name)][1].append(float(val))
    fig, ax = plt.subplots(figsize=(10, 5), dpi=150)
    for i, ((sid, name), (x, y)) in enumerate(sorted(series.items())):
        ax.plot(x, y, color=SERIES[i % len(SERIES)], linewidth=2, label=f"{sid}: {name}")
    ax.axhline(100, color=TEXT2, linewidth=0.8, linestyle="--")
    style(ax, "Material price series, rebased (first month = 100)", "Rebased value")
    ax.legend(frameon=False, fontsize=8, labelcolor=TEXT)
    fig.tight_layout()
    fig.savefig(OUT / "material_index_rebased.png")
    plt.close(fig)
    return None


def chart_bid_escalation(conn):
    rows = query(conn, """
        select bid_id, observation_month, escalation_pct
        from marts.fct_bid_escalation_monthly order by bid_id, observation_month""")
    if not rows:
        return "fct_bid_escalation_monthly is empty (needs FRED data)"
    bids = {}
    for bid, month, pct in rows:
        bids.setdefault(bid, ([], []))
        bids[bid][0].append(month)
        bids[bid][1].append(float(pct))
    fig, ax = plt.subplots(figsize=(10, 5), dpi=150)
    for i, (bid, (x, y)) in enumerate(sorted(bids.items())):
        ax.plot(x, y, color=SERIES[i], linewidth=2, label=bid)
        ax.annotate(f"{bid}: {y[-1]:+.1f}%", (x[-1], y[-1]), xytext=(6, 0),
                    textcoords="offset points", va="center", fontsize=9, color=TEXT)
    ax.axhline(0, color=TEXT2, linewidth=0.8)
    style(ax, "Contract price escalation since bid base month (illustrative bids)", "Escalation, %")
    ax.legend(frameon=False, fontsize=9, labelcolor=TEXT, loc="upper left")
    fig.tight_layout()
    fig.savefig(OUT / "bid_escalation.png")
    plt.close(fig)
    return None


def chart_imports(conn):
    rows = query(conn, """
        select trade_year, round(sum(trade_value_usd) / 1e6, 1)
        from staging.stg_comtrade__flows where is_world_total
        group by 1 order by 1""")
    if not rows:
        return "no Comtrade data"
    latest = rows[-1][0]
    top = query(conn, f"""
        select partner_name, round(sum(trade_value_usd) / 1e6, 1) as usd_m
        from marts.fct_indonesia_pipe_imports where trade_year = {latest}
        group by 1 order by 2 desc limit 8""")
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.8), dpi=150, gridspec_kw={"width_ratios": [1.3, 1]})
    years = [r[0] for r in rows]
    vals = [float(r[1]) for r in rows]
    a1.bar(years, vals, color=SERIES[0], width=0.7)
    for x, v in ((years[-1], vals[-1]), (years[vals.index(max(vals))], max(vals))):
        a1.annotate(f"{v:,.0f}", (x, v), xytext=(0, 4), textcoords="offset points",
                    ha="center", fontsize=9, color=TEXT)
    style(a1, "Indonesia steel pipe imports (HS 7304-7306)", "USD million")
    a1.set_xticks(years)
    a1.tick_params(axis="x", labelrotation=45)
    names = [t[0] for t in top][::-1]
    tv = [float(t[1]) for t in top][::-1]
    a2.barh(names, tv, color=SERIES[0], height=0.6)
    for y, v in enumerate(tv):
        a2.annotate(f"{v:,.0f}", (v, y), xytext=(4, 0), textcoords="offset points",
                    va="center", fontsize=9, color=TEXT)
    style(a2, f"Top origins, {latest}", "")
    a2.grid(axis="y", visible=False)
    a2.grid(axis="x", color=GRID, linewidth=0.8)
    a2.set_xlabel("USD million", color=TEXT2)
    fig.text(0.01, 0.01, "Source: UN Comtrade (reporter: Indonesia, flow: imports).", fontsize=8, color=TEXT2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(OUT / "indonesia_pipe_imports.png")
    plt.close(fig)
    return None


def main():
    OUT.mkdir(exist_ok=True)
    with psycopg.connect(warehouse_dsn()) as conn:
        for fn in (chart_material_index, chart_bid_escalation, chart_imports):
            skipped = fn(conn)
            print(f"{fn.__name__}: {'skipped, ' + skipped if skipped else 'written'}")


if __name__ == "__main__":
    main()
