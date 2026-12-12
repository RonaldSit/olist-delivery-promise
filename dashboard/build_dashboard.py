"""Inject outputs/results.json into dashboard/template.html -> dashboard/index.html.

Run from the project root:  python dashboard/build_dashboard.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
r = json.loads((ROOT / "outputs" / "results.json").read_text())

data = {
    "data": r["data"],
    "kpis": r["kpis"],
    "by_state": r["by_state"],
    "monthly_by_state": r["monthly_by_state"],
    "dose": r["dose_response"],
    "q1": r["q1_review_effect"],
    "placebo": r["q1_placebo_next_order_late"],
    "q2": r["q2_repeat"],
    "q3": r["q3_root_cause"],
    "q4": {k: v for k, v in r["q4_sellers"].items() if k != "pareto"},
    "q5f": r["q5_promise_frontier"],
    "q5a": r["q5_alert"],
    "q5e": r["q5_experiment"],
    "q6": r["q6_value"],
}
payload = json.dumps(data, separators=(",", ":")).replace("</", "<\\/")
html = (ROOT / "dashboard" / "template.html").read_text().replace("__DATA__", payload)
(ROOT / "dashboard" / "index.html").write_text(html)
print(f"wrote dashboard/index.html ({len(html)/1024:.0f} KB)")
