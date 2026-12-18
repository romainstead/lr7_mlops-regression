"""Model-free comparison of committed regression summaries."""
import argparse
import json
import os
from pathlib import Path
from statistics import median


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def evaluate(base, cand):
    try:
        b, c = base["tasks"], cand["tasks"]
        if not b or set(b) != set(c) or base["benchmark"] != cand["benchmark"] or base["data_sha256"] != cand["data_sha256"]:
            raise ValueError("Different tasks or benchmark/data version")
        for group in (b, c):
            for rows in group.values():
                if len(rows) != 3 or {r["repeat"] for r in rows} != {0, 1, 2} or any(type(r["success"]) is not bool for r in rows):
                    raise ValueError("Missing or repeated episode key")
        b_success = {t: sum(r["success"] for r in rr) for t, rr in b.items()}
        c_success = {t: sum(r["success"] for r in rr) for t, rr in c.items()}
        protected = sorted(t for t, n in b_success.items() if n == 3)
        lost = [t for t in protected if c_success[t] < 2]
        gained = sorted(t for t in b if b_success[t] < 2 and c_success[t] >= 2)
        other_drop = sum(b_success[t] - c_success[t] for t in b if t not in protected) / 3
        costs = {}
        review = []
        for field in ("total_tokens", "elapsed_s", "model_calls", "tool_calls", "max_input_tokens", "tool_errors"):
            vals = [[r[field] for rr in group.values() for r in rr if r.get(field) is not None] for group in (b,c)]
            if not all(vals):
                raise ValueError(f"No {field} measurements")
            med = [median(v) for v in vals]
            costs[field] = {"base": med[0], "candidate": med[1], "base_range": [min(vals[0]),max(vals[0])],
                            "candidate_range": [min(vals[1]), max(vals[1])]}
            if field in ("total_tokens", "elapsed_s") and med[1] > med[0] * 1.25:
                review.append(f"{field} median grew by >25%")
        if len(protected) < 5:
            review.append("Fewer than five protected tasks")
        if other_drop >= 1:
            review.append("Unprotected tasks lost at least one task equivalent")
        if not base.get("checks_passed") or not cand.get("checks_passed"):
            status, reasons = "FAIL", ["Model-free checks failed"]
        elif lost:
            status, reasons = "FAIL", ["Protected tasks lost"]
        elif review:
            status, reasons = "REVIEW", review
        else:
            status, reasons = "PASS", ["All thresholds satisfied"]
        signals = []
        for group in (b, c):
            episodes = [r for rr in group.values() for r in rr]
            tool_calls = sum(r.get("tool_calls", 0) for r in episodes)
            signals.append({"tool_error_rate": sum(r.get("tool_errors", 0) for r in episodes) / max(tool_calls, 1),
                            "limit_rate": sum(r.get("stop_reason") in ("max_tools", "max_calls", "context_limit", "output_limit")
                                              for r in episodes) / len(episodes)})
        return {"status": status, "reasons": reasons, "protected": protected, "lost": lost, "gained": gained,
                "base_success": sum(b_success.values()), "candidate_success": sum(c_success.values()), "n": 3*len(b),
                "other_drop": other_drop, "costs": costs, "signals": signals}
    except (ValueError, KeyError, TypeError) as exc:
        return {"status": "ERROR", "reasons": [str(exc)]}


def dashboard(base, cand, result, report_path=None):
    root = Path(__file__).resolve().parent

    def relative(path):
        if report_path is None:
            return path
        return os.path.relpath(root / path, Path(report_path).resolve().parent).replace(os.sep, "/")

    lines = [f"# Регрессионный гейт — {result['status']}", "", *[f"- {r}" for r in result["reasons"]]]
    if result["status"] == "ERROR":
        return "\n".join(lines)+"\n"
    lines += ["", f"База {base['version']} ({base['run_id']}), кандидат {cand['version']} ({cand['run_id']}).",
              f"Манифесты: [{base['version']}]({relative(base['manifest'])}) / [{cand['version']}]({relative(cand['manifest'])}).",
              f"Успешность: {result['base_success']}/{result['n']} → {result['candidate_success']}/{result['n']}.",
              f"Защищаемые задачи: {', '.join(result['protected']) or 'нет'}.",
              f"Падение остальных в эквиваленте задач: {result['other_drop']:.2f}.", "",
              "| Сигнал | База: медиана [min,max] | Кандидат: медиана [min,max] |",
              "|---|---:|---:|"]
    for name, value in result["costs"].items():
        lines += [f"| {name} | {value['base']:.2f} {value['base_range']} | {value['candidate']:.2f} {value['candidate_range']} |"]
    lines += ["", f"Доля ошибок инструментов: {result['signals'][0]['tool_error_rate']:.1%} → {result['signals'][1]['tool_error_rate']:.1%}.",
              f"Доля эпизодов, исчерпавших лимит: {result['signals'][0]['limit_rate']:.1%} → {result['signals'][1]['limit_rate']:.1%}."]
    for label, tasks in (("Потери", result["lost"]), ("Новые решения", result["gained"])):
        lines += ["", f"## {label}"]
        for t in tasks:
            traces = []
            for role, src in (("base",base),("candidate",cand)):
                for rr in src["tasks"][t]:
                    link = rr.get("trace", "#")
                    if report_path is not None and link != "#":
                        link = relative(str(Path(src["manifest"]).parent / link))
                    traces.append(f"{role} {rr['repeat']}: {int(rr['success'])}, [{rr.get('trace_id','—')}]({link})")
            lines += [f"- {t} — " + "; ".join(traces)]
        if not tasks:
            lines += ["Нет."]
    return "\n".join(lines)+"\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--report", type=Path, default=Path("gate_report.md"))
    args = parser.parse_args()
    try:
        base, cand = load(args.base), load(args.candidate)
        result = evaluate(base, cand)
    except (OSError, ValueError) as exc:
        base, cand = {}, {}
        result = {"status": "ERROR", "reasons": [str(exc)]}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(dashboard(base, cand, result, args.report), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False))
    raise SystemExit(1 if result["status"] in ("FAIL", "ERROR") else 0)
