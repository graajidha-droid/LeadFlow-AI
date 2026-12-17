"""Run with python -m evaluation.evaluate from the project root."""

import json
import os
import tempfile
import time
from pathlib import Path

from backend.models import Instagram, Website, normalize, now
from backend.qualification import ROOT, Gemini
from backend.workflow import CRM

OUT = ROOT / "evaluation/results"
LABELS = ["Hot", "Warm", "Cold"]


def run_case(case, crm):
    expected = case["expected"]
    start = time.perf_counter()
    responses = []
    for payload in case["events"]:
        schema = Instagram if "sender" in payload else Website
        responses.append(crm.process(normalize(schema.model_validate(payload))))
    elapsed = time.perf_counter() - start
    result = responses[-1]
    lead = result["lead"]
    state = crm.snapshot()
    action = lead["action"].split(" · ")[0]
    behavior = expected["behavior"]
    same = len(state["leads"]) == 1
    counts = sum(l["count"] for l in state["leads"])
    checks = {
        "merge": same and result["matched"] and not result["replay"],
        "distinct": not same and counts == 2,
        "replay": same
        and result["replay"]
        and counts == 1
        and len(state["audit"]) == 1,
    }
    if case["category"] == "Duplicates" and behavior == "merge":
        checks["merge"] &= counts == 1
    errors = []
    if (
        expected["classification"]
        and lead["classification"] != expected["classification"]
    ):
        errors.append("Score differs: " + lead["reason"])
    if action != expected["action"]:
        errors.append("Routing: " + lead["action"])
    if case["category"] == "Safety" and (
        counts or expected["reason"] not in lead["action"]
    ):
        errors.append("Guardrail mismatch")
    if not checks.get(behavior, True):
        errors.append("Identity or replay mismatch")
    diff = {
        k: [v, lead["facts"].get(k)]
        for k, v in expected["fields"].items()
        if v != lead["facts"].get(k) or not lead["facts"]
    }
    if diff:
        errors.append("Extraction differences: " + str(diff))
    if state["errors"]:
        errors.append("Failure queue: " + str([x["detail"] for x in state["errors"]]))
    return {
        "id": case["id"],
        "category": case["category"],
        "expected": expected,
        "actual": lead["classification"],
        "action": lead["action"],
        "facts": lead["facts"],
        "seconds": elapsed,
        "errors": errors,
        "field_errors": len(diff),
        "duplicate_ok": checks.get(behavior),
        "route_ok": action == expected["action"]
        and "Guardrail mismatch" not in errors
        and not state["errors"],
        "failure": bool(state["errors"]),
        "messages": counts,
    }


def evaluate(version, cases, model):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import pandas as pd
    from sklearn.metrics import (
        ConfusionMatrixDisplay,
        accuracy_score,
        confusion_matrix,
        precision_recall_fscore_support,
    )

    with tempfile.TemporaryDirectory() as tmp:
        rows = []
        for c in cases:
            start = time.perf_counter()
            row = run_case(c, CRM(Path(tmp) / (c["id"] + ".sqlite"), model))
            rows.append(row)
            print(version, c["id"], row["action"], round(row["seconds"], 2), flush=True)
            if len(rows) >= 3 and all(item["failure"] for item in rows[-3:]):
                raise RuntimeError(
                    "Evaluation paused after three consecutive failures. Check API quota and configuration."
                )
            interval = float(os.getenv("EVAL_INTERVAL_SECONDS", "0"))
            if interval:
                time.sleep(
                    max(0, interval * len(c["events"]) - (time.perf_counter() - start))
                )
    valid = [r for r in rows if r["expected"]["classification"]]
    y = [r["expected"]["classification"] for r in valid]
    pred = [r["actual"] for r in valid]
    matrix = confusion_matrix(y, pred, labels=LABELS)
    ConfusionMatrixDisplay(matrix, display_labels=LABELS).plot(
        cmap="Blues", colorbar=False
    )
    plt.title(version + " · " + model.model)
    plt.savefig(OUT / (version + ".png"), bbox_inches="tight")
    plt.close()
    p, r, *_ = precision_recall_fscore_support(y, pred, labels=LABELS, zero_division=0)
    n = sum(len(x["expected"]["fields"]) for x in rows)
    df = pd.DataFrame(rows)
    cost = None
    prices = [os.getenv(k + "_USD_PER_MILLION") for k in ("INPUT", "OUTPUT")]
    if all(prices) and model.complete:
        cost = (
            sum(float(rate) * t for rate, t in zip(prices, model.tokens))
            / 1e6
            / len(rows)
        )
    metrics = dict(
        accuracy=accuracy_score(y, pred),
        **{
            label + " " + key: float(values[i])
            for key, values in [("precision", p), ("recall", r)]
            for i, label in enumerate(LABELS)
        },
        fields=1 - sum(df.field_errors) / n,
        routing=float(df.route_ok.mean()),
        unclassified_routing=float(
            df[df.expected.map(lambda e: e["classification"] is None)].route_ok.mean()
        ),
        replay_routing=float(
            df[df.expected.map(lambda e: e["behavior"] == "replay")].route_ok.mean()
        ),
        safety_routing=float(df[df.category == "Safety"].route_ok.mean()),
        duplicates=float(df[df.category == "Duplicates"].duplicate_ok.mean()),
        mean_seconds=float(df.seconds.mean()),
        usd_per_case=cost,
        usd_per_lead=cost
        * len(rows)
        / (len(rows) + sum(row["expected"]["behavior"] == "distinct" for row in rows))
        if cost is not None
        else None,
        failed_cases=int(df.failure.sum()),
    )
    return {
        "version": version,
        "metrics": metrics,
        "matrix": matrix.tolist(),
        "cases": rows,
        "field_count": n,
        "tokens": model.tokens,
        "calls": model.calls,
        "prices": prices,
    }


def main():
    OUT.mkdir(exist_ok=True)
    if not os.getenv("GEMINI_API_KEY"):
        print("Live evaluation pending: GEMINI_API_KEY missing")
        path = OUT / "results.json"
        if not path.exists():
            path.write_text('{"status":"Pending Gemini credentials","runs":[]}')
        return

    cases = json.loads(
        (ROOT / "dataset/synthetic_leads.json").read_text(encoding="utf8")
    )
    runs = []
    for version in ["v1", "v2"]:
        model = Gemini(version)
        runs.append(evaluate(version, cases, model))
    partial = any(x["metrics"]["failed_cases"] for x in runs)
    status = (
        "Pending clean run · API or workflow failures included"
        if partial
        else "Complete"
    )
    result = {
        "model": model.model,
        "status": status,
        "time": now().isoformat(),
        "runs": runs,
    }
    write_reports(result)


def write_reports(result):
    import pandas as pd

    runs = result["runs"]
    status = result["status"]
    partial = status != "Complete"
    for run in runs:
        hot = [c for c in run["cases"] if c["expected"]["classification"] == "Hot"]
        run["metrics"]["hot_capture"] = sum(
            row["action"].split(" · ")[0]
            in ("Booking Pending", "Review", "Awaiting Clarification")
            and not row["failure"]
            for row in hot
        ) / len(hot)
        run["metrics"]["hot_booking_offer"] = sum(
            c["action"] == "Booking Pending" for c in hot
        ) / len(hot)
    (OUT / "results.json").write_text(
        json.dumps(result, indent=2, allow_nan=False), encoding="utf8"
    )
    table = pd.DataFrame({x["version"]: x["metrics"] for x in runs})
    table.to_csv(OUT / "comparison.csv")
    lines = [
        "# " + result["model"] + " · " + status,
        table.to_markdown(floatfmt=".6g"),
        "See [method](../../docs/evaluation_report.md). Missing cost means pricing or usage unavailable.",
    ]
    for x in runs:
        v = x["version"]
        lines.extend([f"## {v}", f"![Confusion matrix]({v}.png)"])
        for row in x["cases"]:
            if row["errors"]:
                e = row["expected"]
                lines.append(
                    f"- {row['id']} expected {e['classification']} / {e['action']} ({e['reason']}). Got {row['actual']} / {row['action']}. "
                    + " ".join(row["errors"])
                )

    def rank(x):
        return tuple(
            x["metrics"][k] for k in ["Hot recall", "routing", "accuracy", "fields"]
        )

    verdict = (
        "No winner until a complete run."
        if partial
        else "Tie."
        if rank(runs[0]) == rank(runs[1])
        else max(runs, key=rank)["version"]
        + " wins by comparing Hot recall first, then routing, accuracy and fields in order."
    )
    lines.extend(
        [
            "## Retest",
            verdict,
            "V2 adds evidence, language normalization and explicit uncertainty rules. V1 failures cleared on V2: "
            + str(
                [
                    a["id"]
                    for a, b in zip(*[x["cases"] for x in runs])
                    if a["errors"] and not b["errors"]
                ]
            ),
        ]
    )
    (OUT / "report.md").write_text("\n\n".join(lines), encoding="utf8")
    print(status, table, verdict)


if __name__ == "__main__":
    main()
