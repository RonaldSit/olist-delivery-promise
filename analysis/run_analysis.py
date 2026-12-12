"""
Olist delivery-promise case study: statistical analysis layer.

Reads the dbt marts from warehouse/olist.duckdb and writes every number the
README, decision memo and dashboard use to outputs/results.json (plus CSVs).

Questions answered
  Q1  How much does a late delivery hurt the review, after controls?
  Q2  Does a late first order reduce repeat purchase?
  Q3  Where does lateness come from: seller hand-off or carrier transit?
  Q4  Which sellers are credibly worse than the platform (with shrinkage)?
  Q5  Could a route-aware promise be shorter AND more reliable? (time-based backtest)
  Q6  What is it worth?

Run:  python analysis/run_analysis.py   (from the project root, after `dbt build`)
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pyfixest as pf
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "warehouse" / "olist.duckdb"
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)

SEED = 7
rng = np.random.default_rng(SEED)
results: dict = {"meta": {"seed": SEED}}


def load() -> pd.DataFrame:
    con = duckdb.connect(str(DB), read_only=True)
    df = con.sql("select * from main_marts.fct_orders").df()
    con.close()
    return df


def wilson(k: float, n: float, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (np.nan, np.nan)
    p = k / n
    d = 1 + z**2 / n
    c = (p + z**2 / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / d
    return (c - h, c + h)


def tidy(fit, term: str) -> dict:
    t = fit.tidy().loc[term]
    return {
        "estimate": float(t["Estimate"]),
        "se": float(t["Std. Error"]),
        "ci_low": float(t["2.5%"]),
        "ci_high": float(t["97.5%"]),
        "p": float(t["Pr(>|t|)"]),
        "n": int(fit._N),
    }


# --------------------------------------------------------------------------
# Analysis frame
# --------------------------------------------------------------------------
raw = load()
delivered = raw[(raw.order_status == "delivered") & raw.delivered_at.notna()].copy()
n_raw_delivered = len(delivered)
delivered = delivered[~(delivered.dq_handoff_before_purchase.fillna(False) | delivered.dq_delivered_before_handoff.fillna(False))]
delivered["purchase_month"] = pd.to_datetime(delivered.purchase_month)
# 2017-01 .. 2018-08: drops the sparse launch months and the truncated tail.
base = delivered[(delivered.purchase_month >= "2017-01-01") & (delivered.purchase_month <= "2018-08-01")].copy()
base["late"] = base.is_late.astype(int)
base["neg"] = base.is_negative.astype(float)
base["five"] = base.is_five_star.astype(float)
base["log_value"] = np.log1p(base.items_value)
base["log_freight"] = np.log1p(base.freight_value)
base["multi_seller"] = (base.n_sellers > 1).astype(int)
base["month"] = base.purchase_month.dt.strftime("%Y-%m")
reviewed = base[base.review_score.notna()].copy()

results["data"] = {
    "orders_total": int(len(raw)),
    "delivered_orders": int(n_raw_delivered),
    "excluded_timeline_anomalies": int(n_raw_delivered - len(delivered)),
    "analysis_orders": int(len(base)),
    "analysis_orders_with_review": int(len(reviewed)),
    "window": "2017-01 to 2018-08 purchases",
    "sellers": int(base.seller_id.nunique()),
    "customers": int(base.customer_unique_id.nunique()),
}

# --------------------------------------------------------------------------
# Headline KPIs + monthly trend + by state
# --------------------------------------------------------------------------
results["kpis"] = {
    "late_rate": float(base.late.mean()),
    "avg_promised_days": float(base.promised_days.mean()),
    "avg_lead_days": float(base.lead_days.mean()),
    "median_days_early_when_on_time": float(-base.loc[base.late == 0, "days_late"].median()),
    "avg_review": float(reviewed.review_score.mean()),
    "five_star_rate": float(reviewed.five.mean()),
    "negative_rate": float(reviewed.neg.mean()),
    "gmv_brl": float(base.items_value.sum()),
    "repeat_customer_share": float((base.groupby("customer_unique_id").size() > 1).mean()),
}

monthly = (
    base.groupby("month")
    .agg(orders=("order_id", "size"), late_rate=("late", "mean"), gmv=("items_value", "sum"),
         promised_days=("promised_days", "mean"), lead_days=("lead_days", "mean"))
    .join(reviewed.groupby("month").agg(avg_review=("review_score", "mean"), negative_rate=("neg", "mean")))
    .reset_index()
)
monthly.to_csv(OUT / "monthly_kpis.csv", index=False)
results["monthly"] = monthly.round(4).to_dict(orient="records")

state = (
    base.groupby("customer_state")
    .agg(orders=("order_id", "size"), late_rate=("late", "mean"), promised_days=("promised_days", "mean"),
         lead_days=("lead_days", "mean"))
    .join(reviewed.groupby("customer_state").agg(avg_review=("review_score", "mean")))
    .reset_index()
    .sort_values("orders", ascending=False)
)
state.to_csv(OUT / "state_kpis.csv", index=False)
results["by_state"] = state.round(4).to_dict(orient="records")

# Monthly by state, for the dashboard filter
ms = (
    base.groupby(["customer_state", "month"])
    .agg(orders=("order_id", "size"), late=("late", "sum"))
    .join(reviewed.groupby(["customer_state", "month"]).agg(neg=("neg", "sum"), reviews=("neg", "size")))
    .reset_index()
)
results["monthly_by_state"] = ms.fillna(0).to_dict(orient="records")

# --------------------------------------------------------------------------
# Q1  Lateness -> review
# --------------------------------------------------------------------------
bins = [-1000, -15, -8, -1, 0, 3, 7, 14, 1000]
labels = ["15+ early", "8-14 early", "1-7 early", "on the day", "1-3 late", "4-7 late", "8-14 late", "15+ late"]
reviewed["late_bucket"] = pd.cut(reviewed.days_late, bins=bins, labels=labels)
dose = []
for b, g in reviewed.groupby("late_bucket", observed=True):
    k_neg, k_five, n = g.neg.sum(), g.five.sum(), len(g)
    lo, hi = wilson(k_neg, n)
    lo5, hi5 = wilson(k_five, n)
    dose.append({"bucket": str(b), "orders": int(n), "negative_rate": k_neg / n, "neg_ci": [lo, hi],
                 "five_star_rate": k_five / n, "five_ci": [lo5, hi5], "avg_review": float(g.review_score.mean())})
results["dose_response"] = dose
pd.DataFrame(dose).to_csv(OUT / "dose_response.csv", index=False)

controls = "log_value + log_freight + n_items + multi_seller + promised_days"
specs = {
    "naive": "{y} ~ late",
    "controls_fe": "{y} ~ late + " + controls + " | category + customer_state + month",
    "within_seller": "{y} ~ late + " + controls + " | category + customer_state + month + seller_id",
}
q1 = {}
for y in ["neg", "five", "review_score"]:
    q1[y] = {}
    for name, f in specs.items():
        fit = pf.feols(f.format(y=y), data=reviewed, vcov={"CRV1": "seller_id"})
        q1[y][name] = tidy(fit, "late")
results["q1_review_effect"] = q1

# Dose-response inside the strictest spec (reference = delivered early or on time)
reviewed["lb_1_3"] = reviewed.days_late.between(1, 3).astype(int)
reviewed["lb_4_7"] = reviewed.days_late.between(4, 7).astype(int)
reviewed["lb_8p"] = (reviewed.days_late >= 8).astype(int)
fit_d = pf.feols("neg ~ lb_1_3 + lb_4_7 + lb_8p + " + controls + " | category + customer_state + month + seller_id",
                 data=reviewed, vcov={"CRV1": "seller_id"})
results["q1_dose_within_seller"] = {t: tidy(fit_d, t) for t in ["lb_1_3", "lb_4_7", "lb_8p"]}

# Placebo: does lateness of the NEXT order a seller ships predict this review? It should not.
# (Guards against "bad sellers get both late deliveries and bad reviews" leaking through.)
seller_sorted = reviewed.sort_values(["seller_id", "purchased_at"]).copy()
seller_sorted["next_late"] = seller_sorted.groupby("seller_id").late.shift(-1)
plc = seller_sorted.dropna(subset=["next_late"])
fit_p = pf.feols("neg ~ next_late + late + " + controls + " | category + customer_state + month + seller_id",
                 data=plc, vcov={"CRV1": "seller_id"})
results["q1_placebo_next_order_late"] = tidy(fit_p, "next_late")

# Text evidence: do negative reviews talk about delivery? (keyword tagger, Portuguese)
deliv_terms = re.compile(r"entreg|cheg|atras|prazo|receb|demor|correio|transport", re.I)
neg_text = reviewed[(reviewed.neg == 1) & reviewed.review_comment_message.notna()].copy()
neg_text["mentions_delivery"] = neg_text.review_comment_message.str.contains(deliv_terms)
results["q1_text"] = {
    "negative_reviews_with_text": int(len(neg_text)),
    "share_mentioning_delivery_when_late": float(neg_text.loc[neg_text.late == 1, "mentions_delivery"].mean()),
    "share_mentioning_delivery_when_on_time": float(neg_text.loc[neg_text.late == 0, "mentions_delivery"].mean()),
    "terms": deliv_terms.pattern,
}

# --------------------------------------------------------------------------
# Q2  Late first order -> repeat purchase within 180 days
# --------------------------------------------------------------------------
last_purchase = delivered.purchased_at.max()
cutoff = last_purchase - pd.Timedelta(days=180)
first = base[base.is_first_order & (base.purchased_at <= cutoff)].copy()
first["repeat180"] = (first.days_to_next_purchase.notna() & (first.days_to_next_purchase <= 180)).astype(float)
q2 = {"cutoff_purchase_date": str(cutoff.date()), "first_orders": int(len(first)),
      "repeat_rate_on_time": float(first.loc[first.late == 0, "repeat180"].mean()),
      "repeat_rate_late": float(first.loc[first.late == 1, "repeat180"].mean())}
for name, f in {"naive": "repeat180 ~ late",
                "controls_fe": "repeat180 ~ late + " + controls + " | category + customer_state + month"}.items():
    q2[name] = tidy(pf.feols(f, data=first, vcov={"CRV1": "seller_id"}), "late")
# Mechanism check: does the review itself predict coming back?
fr = first[first.review_score.notna()]
q2["neg_review_assoc"] = tidy(pf.feols("repeat180 ~ neg + " + controls + " | category + customer_state + month",
                                       data=fr, vcov={"CRV1": "seller_id"}), "neg")
results["q2_repeat"] = q2

# --------------------------------------------------------------------------
# Q3  Root cause: seller hand-off vs carrier
# --------------------------------------------------------------------------
late = base[base.late == 1]
ontime = base[base.late == 0]
missed = base.seller_missed_handoff.fillna(False)
q3 = {
    "share_of_late_with_missed_handoff": float(late.seller_missed_handoff.fillna(False).mean()),
    "late_rate_if_missed_handoff": float(base.loc[missed, "late"].mean()),
    "late_rate_if_handoff_on_time": float(base.loc[~missed, "late"].mean()),
    "share_orders_missed_handoff": float(missed.mean()),
    "median_handling_days_late": float(late.seller_handling_days.median()),
    "median_handling_days_on_time": float(ontime.seller_handling_days.median()),
    "median_transit_days_late": float(late.carrier_transit_days.median()),
    "median_transit_days_on_time": float(ontime.carrier_transit_days.median()),
}
# Counterfactual: had the seller handed off by the shipping limit (carrier time unchanged),
# would the order have arrived on time?
lm = late[late.seller_missed_handoff.fillna(False)].copy()
slip = (lm.handed_to_carrier_at - lm.shipping_limit_at)
lm["cf_delivered"] = lm.delivered_at - slip
lm["cf_on_time"] = lm.cf_delivered.dt.normalize() <= lm.promised_at.dt.normalize()
q3["late_orders_saved_by_sla"] = int(lm.cf_on_time.sum())
q3["late_orders_total"] = int(len(late))
q3["share_of_late_saved_by_sla"] = float(lm.cf_on_time.sum() / len(late))
# Stage decomposition for the dashboard: mean days per stage, late vs on time
stage = []
for lab, g in [("On time", ontime), ("Late", late)]:
    approval = (g.approved_at - g.purchased_at).dt.total_seconds() / 86400
    stage.append({"group": lab, "approval": float(approval.mean()),
                  "seller_handling": float(g.seller_handling_days.mean()),
                  "carrier_transit": float(g.carrier_transit_days.mean())})
q3["stages"] = stage
# Route view: late rate by seller state -> customer region
route = (base.groupby("route").agg(orders=("order_id", "size"), late_rate=("late", "mean"),
                                   promised=("promised_days", "mean"), lead=("lead_days", "mean"))
         .query("orders >= 300").sort_values("late_rate", ascending=False).reset_index())
route.to_csv(OUT / "routes.csv", index=False)
q3["worst_routes"] = route.head(10).round(4).to_dict(orient="records")
q3["late_share_from_routes_over_10pct"] = float(
    base[base.route.isin(route[route.late_rate > 0.10].route)].late.sum() / base.late.sum())
q3["late_share_sp_rj"] = float(base[base.route == "SP>RJ"].late.sum() / base.late.sum())
results["q3_root_cause"] = q3

# --------------------------------------------------------------------------
# Q4  Seller scorecard with empirical-Bayes shrinkage (beta-binomial)
# --------------------------------------------------------------------------
sel = base.groupby("seller_id").agg(orders=("order_id", "size"), late=("late", "sum"),
                                    seller_state=("seller_state", "first"),
                                    gmv=("items_value", "sum")).reset_index()
platform = base.late.mean()
# Method-of-moments prior from sellers with >= 20 orders
s20 = sel[sel.orders >= 20]
p_hat = s20.late / s20.orders
m, v = p_hat.mean(), p_hat.var()
v_binom = (m * (1 - m) / s20.orders).mean()
v_true = max(v - v_binom, 1e-6)
k = m * (1 - m) / v_true - 1
alpha, beta = m * k, (1 - m) * k
sel["raw_rate"] = sel.late / sel.orders
sel["eb_rate"] = (sel.late + alpha) / (sel.orders + alpha + beta)
sel["p_worse_2x"] = 1 - stats.beta.cdf(2 * platform, sel.late + alpha, sel.orders - sel.late + beta)
sel["flag"] = (sel.p_worse_2x > 0.9) & (sel.orders >= 10)
sel = sel.sort_values("late", ascending=False)
sel["cum_late_share"] = sel.late.cumsum() / sel.late.sum()
n_sel = len(sel)
top10 = sel.head(int(np.ceil(n_sel * 0.10)))
flagged = sel[sel.flag]
results["q4_sellers"] = {
    "prior_alpha": float(alpha), "prior_beta": float(beta), "platform_late_rate": float(platform),
    "sellers": int(n_sel),
    "top10pct_share_of_late": float(top10.late.sum() / sel.late.sum()),
    "top10pct_share_of_orders": float(top10.orders.sum() / sel.orders.sum()),
    "flagged_sellers": int(len(flagged)),
    "flagged_share_of_late": float(flagged.late.sum() / sel.late.sum()),
    "flagged_share_of_orders": float(flagged.orders.sum() / sel.orders.sum()),
    "flagged_share_of_gmv": float(flagged.gmv.sum() / sel.gmv.sum()),
    "pareto": [{"seller_pct": float(p), "late_share": float(sel.cum_late_share.iloc[max(int(np.ceil(n_sel * p)) - 1, 0)])}
               for p in [0.01, 0.02, 0.05, 0.10, 0.20, 0.30, 0.50, 0.75, 1.0]],
    # anonymised scatter for the funnel plot (volume vs shrunken rate)
    "scatter": sel[sel.orders >= 10][["orders", "raw_rate", "eb_rate", "flag"]]
    .assign(raw_rate=lambda d: d.raw_rate.round(4), eb_rate=lambda d: d.eb_rate.round(4))
    .to_dict(orient="records"),
}
sel.drop(columns=["seller_id"]).assign(seller_rank=range(1, n_sel + 1)).to_csv(OUT / "seller_scorecard_anonymised.csv", index=False)

# --------------------------------------------------------------------------
# Q5  Could the promise be shorter at the same reliability? + an at-risk alert
# --------------------------------------------------------------------------
# Every model below only uses information available at purchase (or hand-off) time.
def quantile_tables(hist: pd.DataFrame, q: float, col: str = "lead_days", key: str = "route") -> tuple:
    r = hist.groupby(key)[col].agg(["size", lambda s: s.quantile(q)])
    r.columns = ["n", "qv"]
    return r[r.n >= 30].qv, hist.groupby("customer_state")[col].quantile(q), float(hist[col].quantile(q))


def apply_tables(t: pd.DataFrame, tables: tuple, key: str = "route") -> pd.Series:
    r, s, g = tables
    return t[key].map(r).fillna(t.customer_state.map(s)).fillna(g)


def static_promise(train_df: pd.DataFrame, t: pd.DataFrame, q: float) -> pd.Series:
    return np.ceil(apply_tables(t, quantile_tables(train_df, q)))


def rolling_promise(t: pd.DataFrame, q: float, lag: int = 30, window: int = 60) -> pd.Series:
    """Refreshed monthly from orders bought 90..30 days earlier and already delivered."""
    out = pd.Series(index=t.index, dtype=float)
    for m, tm in t.groupby("purchase_month"):
        lo, hi = m - pd.Timedelta(days=lag + window), m - pd.Timedelta(days=lag)
        hist = delivered[(delivered.purchased_at >= lo) & (delivered.purchased_at < hi) & (delivered.delivered_at < m)]
        out.loc[tm.index] = np.ceil(apply_tables(tm, quantile_tables(hist, q)))
    return out


def ev(t: pd.DataFrame, promise: pd.Series) -> dict:
    return {"avg_promise_days": float(promise.mean()), "late_rate": float((t.lead_days > promise).mean())}


train = base[(base.purchase_month >= "2017-01-01") & (base.purchase_month <= "2017-09-01")]
valid = base[(base.purchase_month >= "2017-10-01") & (base.purchase_month <= "2017-12-01")]
train_full = base[(base.purchase_month >= "2017-01-01") & (base.purchase_month <= "2017-12-01")]
test = base[(base.purchase_month >= "2018-01-01") & (base.purchase_month <= "2018-08-01")]
grid = [0.85, 0.88, 0.90, 0.92, 0.94, 0.95, 0.96, 0.97, 0.98]
frontier = {"olist_test": ev(test, test.promised_days), "olist_validation": ev(valid, valid.promised_days),
            "static_validation": [], "static_test": [], "rolling_validation": [], "rolling_test": []}
for q in grid:
    frontier["static_validation"].append({"q": q, **ev(valid, static_promise(train, valid, q))})
    frontier["static_test"].append({"q": q, **ev(test, static_promise(train_full, test, q))})
    frontier["rolling_validation"].append({"q": q, **ev(valid, rolling_promise(valid, q))})
    frontier["rolling_test"].append({"q": q, **ev(test, rolling_promise(test, q))})


def days_at_equal_reliability(curve: list, target: float) -> float:
    """Linear interpolation of the promise length at which a model matches a late rate."""
    c = sorted(curve, key=lambda r: r["late_rate"])
    xs = [r["late_rate"] for r in c]
    ys = [r["avg_promise_days"] for r in c]
    return float(np.interp(target, xs, ys))


tgt_t, tgt_v = frontier["olist_test"]["late_rate"], frontier["olist_validation"]["late_rate"]
frontier["equal_reliability_days"] = {
    "olist_test": frontier["olist_test"]["avg_promise_days"],
    "static_test": days_at_equal_reliability(frontier["static_test"], tgt_t),
    "rolling_test": days_at_equal_reliability(frontier["rolling_test"], tgt_t),
    "olist_validation": frontier["olist_validation"]["avg_promise_days"],
    "static_validation": days_at_equal_reliability(frontier["static_validation"], tgt_v),
    "rolling_validation": days_at_equal_reliability(frontier["rolling_validation"], tgt_v),
}
results["q5_promise_frontier"] = frontier

# At-risk alert at carrier hand-off: flag when the days left before the promise are fewer than
# the route's q-th percentile carrier transit time (learned on 2017). Threshold picked on validation.
def alert_eval(t: pd.DataFrame, tables: tuple) -> dict:
    left = (t.promised_at.dt.normalize() - t.handed_to_carrier_at.dt.normalize()).dt.days
    need = apply_tables(t, tables)
    flag = left < need
    tp = int((flag & (t.late == 1)).sum())
    return {"flag_rate": float(flag.mean()), "precision": float(tp / max(flag.sum(), 1)),
            "recall": float(tp / max((t.late == 1).sum(), 1)), "flagged": int(flag.sum())}


alert = {"validation": [], "test": []}
for q in [0.5, 0.75, 0.9, 0.95]:
    alert["validation"].append({"q": q, **alert_eval(valid, quantile_tables(train, q, col="carrier_transit_days"))})
    alert["test"].append({"q": q, **alert_eval(test, quantile_tables(train_full, q, col="carrier_transit_days"))})
# choose the q with the best F1 on validation
f1 = lambda r: 2 * r["precision"] * r["recall"] / max(r["precision"] + r["recall"], 1e-9)
alert["q_star"] = max(alert["validation"], key=f1)["q"]
alert["test_chosen"] = next(r for r in alert["test"] if r["q"] == alert["q_star"])
alert["base_late_rate_test"] = float(test.late.mean())
results["q5_alert"] = alert

# Experiment design for the proactive-message pilot on alerted orders (two-proportion z-test power).
tbl = quantile_tables(train_full, alert["q_star"], col="carrier_transit_days")
left = (test.promised_at.dt.normalize() - test.handed_to_carrier_at.dt.normalize()).dt.days
flagged_t = test[left < apply_tables(test, tbl)]
p0 = float(flagged_t.neg.mean())
mde = 0.03
p1 = p0 - mde
z_a, z_b = stats.norm.ppf(0.975), stats.norm.ppf(0.80)
pbar = (p0 + p1) / 2
n_arm = ((z_a * np.sqrt(2 * pbar * (1 - pbar)) + z_b * np.sqrt(p0 * (1 - p0) + p1 * (1 - p1))) / mde) ** 2
per_week = len(flagged_t) / (test.purchased_at.max() - test.purchased_at.min()).days * 7
results["q5_experiment"] = {"baseline_negative_rate_flagged": p0, "mde_pp": mde * 100, "alpha": 0.05, "power": 0.8,
                            "n_per_arm": int(np.ceil(n_arm)), "flagged_per_week": float(per_week),
                            "weeks_needed": float(2 * np.ceil(n_arm) / per_week)}

# --------------------------------------------------------------------------
# Q6  What it is worth (last 12 months of data = 2017-09..2018-08)
# --------------------------------------------------------------------------
l12 = base[(base.purchase_month >= "2017-09-01") & (base.purchase_month <= "2018-08-01")]
neg_effect = q1["neg"]["within_seller"]["estimate"]
late_l12 = int(l12.late.sum())
saved_share = q3["share_of_late_saved_by_sla"]
aov = float(l12.items_value.mean() + l12.freight_value.mean())
rep_effect = q2["controls_fe"]["estimate"]
first_late_l12 = int(l12[l12.is_first_order].late.sum())
results["q6_value"] = {
    "period": "2017-09..2018-08",
    "orders": int(len(l12)), "late_orders": late_l12, "gmv_brl": float(l12.items_value.sum()),
    "late_gmv_brl": float(l12.loc[l12.late == 1, "items_value"].sum()),
    "negative_reviews_from_lateness": float(late_l12 * neg_effect),
    "sla_late_orders_avoided": float(late_l12 * saved_share),
    "sla_negative_reviews_avoided": float(late_l12 * saved_share * neg_effect),
    "avg_order_value_brl": aov,
    "repeat_orders_lost_to_lateness": float(first_late_l12 * max(-rep_effect, 0)),
    "repeat_revenue_lost_brl": float(first_late_l12 * max(-rep_effect, 0) * aov),
    "assumptions": [
        "Review effect = within-seller estimate of late on P(1-2 star).",
        "SLA scenario: sellers that missed the hand-off limit hand off on time; carrier time unchanged.",
        "Repeat revenue uses the point estimate of the late-first-order effect on 180-day repurchase and average order value.",
    ],
}

(OUT / "results.json").write_text(json.dumps(results, indent=2, default=float))
print(json.dumps({k: results[k] for k in ["q5_experiment", "q6_value"]},
                 indent=1, default=float)[:9000])
print(json.dumps({k: v for k, v in results["q4_sellers"].items() if k != "scatter"}, indent=1))
