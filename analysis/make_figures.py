"""Static PNG charts for the README, drawn from outputs/results.json."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
R = json.loads((ROOT / "outputs" / "results.json").read_text())
OUT = ROOT / "outputs" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
BLUE, ORANGE, GREEN, MUTE, INK, INK2, GRID = "#257de0", "#f47230", "#00b894", "#b9c0c5", "#191919", "#666666", "#e7e7e7"
plt.rcParams.update({"font.size": 11, "axes.edgecolor": "#c2c2c2", "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": GRID, "axes.axisbelow": True, "figure.dpi": 150})
pct = lambda v: f"{v*100:.0f}%"

# 1. dose-response
d = R["dose_response"]
fig, ax = plt.subplots(figsize=(9, 4.2))
x = range(len(d))
rates = [b["negative_rate"] for b in d]
err = [[b["negative_rate"] - b["neg_ci"][0] for b in d], [b["neg_ci"][1] - b["negative_rate"] for b in d]]
ax.bar(x, rates, width=0.55, color=[BLUE if "late" in b["bucket"] else MUTE for b in d], yerr=err, ecolor=INK, capsize=0)
for i, r in enumerate(rates):
    ax.text(i, r + 0.03, pct(r), ha="center", color=INK, fontweight="bold")
ax.axhline(R["kpis"]["negative_rate"], color=INK2, ls="--", lw=1.2)
ax.set_xticks(list(x), [b["bucket"].replace(" ", "\n", 1) for b in d])
ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1, decimals=0))
ax.set_title(f"Share of orders reviewed 1–2 stars, by arrival vs promised date\n(dashed line: platform average, {pct(R['kpis']['negative_rate'])}; whiskers: 95% CI)", loc="left", color=INK)
ax.grid(axis="x", visible=False)
fig.tight_layout(); fig.savefig(OUT / "dose_response.png"); plt.close(fig)

# 2. stages
s = R["q3_root_cause"]["stages"]
fig, ax = plt.subplots(figsize=(9, 3.3))
keys = [("approval", "Payment approval", BLUE), ("seller_handling", "Seller handling", ORANGE), ("carrier_transit", "Carrier transit", GREEN)]
for i, g in enumerate(s):
    left = 0
    for k, lab, c in keys:
        ax.barh(i, g[k], left=left, height=0.5, color=c, label=lab if i == 0 else None, edgecolor="white", linewidth=1.5)
        if g[k] > 2:
            ax.text(left + 0.4, i, f"{g[k]:.1f}d", va="center", color="white", fontweight="bold")
        left += g[k]
    ax.text(left + 0.4, i, f"{left:.1f} days", va="center", color=INK)
ax.set_yticks(range(len(s)), [g["group"] for g in s])
ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), frameon=False, ncol=3)
ax.set_title("Average days per stage: late orders lose the time with the carrier", loc="left", color=INK)
ax.grid(axis="y", visible=False)
fig.tight_layout(); fig.savefig(OUT / "stages.png"); plt.close(fig)

# 3. promise frontier
f = R["q5_promise_frontier"]
fig, ax = plt.subplots(figsize=(7, 4.2))
for key, lab, c in [("static_test", "Fixed route model", BLUE), ("rolling_test", "Monthly-refreshed route model", ORANGE)]:
    ax.plot([p["avg_promise_days"] for p in f[key]], [p["late_rate"] for p in f[key]], "-o", color=c, lw=2, ms=5, label=lab)
o = f["olist_test"]
ax.scatter([o["avg_promise_days"]], [o["late_rate"]], s=80, color=GREEN, zorder=5, label="Olist today", edgecolor="white", linewidth=1.5)
ax.set_xlabel("Average promised days"); ax.set_ylabel("Late rate")
ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1, decimals=0))
ax.legend(frameon=False)
ax.set_title("Promise length vs late rate, 2018 back-test", loc="left", color=INK)
fig.tight_layout(); fig.savefig(OUT / "promise_frontier.png"); plt.close(fig)
print("figures written to", OUT)
