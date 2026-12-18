import json
from statistics import median

from data_io import ROOT
from evaluate import latest, read, rows_from, dump
from gate import dashboard, evaluate


def compact(value, limit=280):
    text = json.dumps(value, ensure_ascii=False)
    return text if len(text) <= limit else text[:limit] + "…"


def normalized_messages(messages):
    cleaned = []
    for msg in messages:
        # The API assigns fresh call IDs on each run. They are transport correlation
        # identifiers; compare the actual function and content to locate behavioral changes.
        item = {k: v for k, v in msg.items() if k != "tool_call_id"}
        if "tool_calls" in item and item["tool_calls"]:
            item["tool_calls"] = [{k: v for k, v in call.items() if k != "id"}
                                  for call in item["tool_calls"]]
        cleaned.append(item)
    return cleaned


def first_difference(a, b):
    for i in range(max(len(a), len(b))):
        x = a[i] if i < len(a) else {}
        y = b[i] if i < len(b) else {}
        if x.get("kind") != y.get("kind"):
            return f"Событие {i+1}: {x.get('kind')} → {y.get('kind')}."
        if x.get("kind") == "model":
            req_x, req_y = x.get("request", {}), y.get("request", {})
            old, new = normalized_messages(req_x.get("messages", [])), normalized_messages(req_y.get("messages", []))
            if old != new:
                for j, (m,n) in enumerate(zip(old,new)):
                    if m != n:
                        u,v = m.get("content"), n.get("content")
                        if isinstance(u,str) and isinstance(v,str):
                            return f"Событие {i+1}, сообщение {j+1}, {m['role']}: длина {len(u)} → {len(v)} символов; начало {compact(u)} → {compact(v)}; конец нового {compact(v[-100:])}."
                        return f"Событие {i+1}, сообщение {j+1}: {compact(m)} → {compact(n)}."
                return f"Событие {i+1}: история изменена, {len(old)} → {len(new)} сообщений."
            if req_x.get("tools") != req_y.get("tools"):
                return f"Событие {i+1}: изменились схемы функций, до чтения среды."
            def response(event):
                choices = event.get("response", {}).get("choices", [])
                message = choices[0]["message"] if choices else {}
                return {"content": message.get("content"),
                        "calls": [c["function"] for c in message.get("tool_calls") or []]}
            if response(x) != response(y):
                return f"Событие {i+1}: ответ модели {compact(response(x))} → {compact(response(y))}."
        if x.get("kind") == "tool":
            fields = ("name", "arguments", "result", "error")
            if any(x.get(k) != y.get(k) for k in fields):
                return f"Событие {i+1}: инструмент {compact({k:x.get(k) for k in fields})} → {compact({k:y.get(k) for k in fields})}."
    return "Последовательность и содержимое событий совпали."


def trace(row, version):
    return read((ROOT / "eval" / version / row["trace"]).resolve())


def generate():
    base = read(ROOT / "eval/base/summary.json")
    dev = latest("dev")
    rows = rows_from(dev)
    on = {r["task_id"]:r for r in rows if r["condition"]=="trace_on"}
    off = {r["task_id"]:r for r in rows if r["condition"]=="trace_off"}
    assert set(on)==set(off) and len(on)==10
    lines = ["# Таблицы ЛР7", "", f"Цена трейсинга, run_id {dev.name}, N=10 на условие.", "",
             "| Условие | Успех | Медиана времени, с | Min–max | Вход | Выход |",
             "|---|---:|---:|---:|---:|---:|"]
    for name, group in (("Вкл",on),("Выкл",off)):
        values = [r["elapsed_s"] for r in group.values()]
        lines += [f"| {name} | {sum(r['success'] for r in group.values())}/10 | {median(values):.3f} | {min(values):.3f}–{max(values):.3f} | "
                  f"{sum(r['input_tokens'] or 0 for r in group.values())} | {sum(r['output_tokens'] or 0 for r in group.values())} |"]
    mismatches = [t for t in on if any(on[t].get(k)!=off[t].get(k) for k in ("success","input_tokens","output_tokens"))]
    lines += ["", f"Несовпадения исхода или токенов: {mismatches}.", ""]
    statuses = {}
    for name in ("aa","candidate","repair","second"):
        dest = ROOT / "eval" / name
        if not (dest/"summary.json").exists():
            continue
        cand = read(dest/"summary.json")
        result = evaluate(base,cand)
        statuses[name] = result
        (dest / "dashboard.md").write_text(dashboard(base,cand,result,dest/"dashboard.md"), encoding="utf-8")
        lines += [f"## {name}: {result['status']}", "", f"Серия {cand['run_id']}. Дашборд: eval/{name}/dashboard.md.",
                  f"База {base['run_id']}: {result['base_success']}/{result['n']}. Кандидат {result['candidate_success']}/{result['n']}.",
                  f"Защищаемые: {result['protected']}. Потери: {result['lost']}. Новые: {result['gained']}. Причина: {result['reasons']}.",
                  "", "| Показатель | База | Кандидат |", "|---|---:|---:|"]
        for field,val in result["costs"].items():
            lines += [f"| {field} | {val['base']:.2f} {val['base_range']} | {val['candidate']:.2f} {val['candidate_range']} |"]
        # Analyze all protected losses; if no loss, investigate the largest token increase.
        task_ids = result["lost"] or [max(base["tasks"], key=lambda t: sum(r["total_tokens"] or 0 for r in cand["tasks"][t]) -
                                                                 sum(r["total_tokens"] or 0 for r in base["tasks"][t]))]
        for t in task_ids:
            c = next((r for r in cand["tasks"][t] if not r["success"]), cand["tasks"][t][0])
            b = next(r for r in base["tasks"][t] if r["repeat"] == c["repeat"])
            a_trace, c_trace = trace(b,"base"),trace(c,name)
            lines += ["", f"- {t}, повтор {c['repeat']}. Трейсы {b['trace_id']} и {c['trace_id']}.",
                      f"  - Запрос: {a_trace['query']}",
                      f"  - {first_difference(a_trace['events'],c_trace['events'])}",
                      f"  - Ответ базы: {a_trace.get('answer')}",
                      f"  - Ответ кандидата: {c_trace.get('answer')}"]
    (ROOT / "eval/tables.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    dump(ROOT / "eval/analysis.json", {"mismatches":mismatches,"statuses":statuses})
    print(ROOT / "eval/tables.md")


if __name__ == "__main__":
    generate()
