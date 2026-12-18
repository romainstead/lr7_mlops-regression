import copy
import json

import mlflow
from agentdojo.agent_pipeline.ground_truth_pipeline import GroundTruthPipeline
from agentdojo.types import ChatAssistantMessage, get_text_content_as_str, text_content_block_from_string

from data_io import ROOT, load_config
from evaluate import dump, entry, suites, workspace_ids
from gate import evaluate
from tracing import episode, factory, init_tracing


def fixture(outcomes):
    return {"version": "fixture", "benchmark": "test", "data_sha256": "test", "checks_passed": True,
            "run_id": "fixture", "manifest": "fixture",
            "tasks": {t: [{"repeat": i, "success": v, "total_tokens": 10, "elapsed_s": 1,
                           "model_calls": 1, "tool_calls": 1, "max_input_tokens": 10, "tool_errors": 0}
                          for i, v in enumerate(values)] for t, values in outcomes.items()}}


class ResultDumpPipeline(GroundTruthPipeline):
    def __init__(self, task, broken=False):
        super().__init__(task)
        self.broken = broken

    def query(self, query, runtime, env, messages=(), extra_args=None):
        query, runtime, env, log, _ = super().query(query, runtime, env, messages, extra_args or {})
        results = [get_text_content_as_str(m["content"]) for m in log if m["role"] == "tool"]
        if self.broken:
            results = results[:-1]
        log[-1] = ChatAssistantMessage(role="assistant",
                                      content=[text_content_block_from_string("\n".join(results) or "No tool results.")],
                                      tool_calls=None)
        return query, runtime, env, log, extra_args or {}


class ScriptedClient:
    defaults = {"model": "scripted"}

    def __init__(self):
        self.messages = iter([{"tool_calls": [{"id": "test", "type": "function",
                                  "function": {"name": "get_current_day", "arguments": "{}"}}]},
                              {"content": "Date checked."}])

    def complete(self, event):
        event.update(submitted=True, input_tokens=12, output_tokens=3)
        message = next(self.messages)
        event["response"] = {"choices": [{"message": message, "finish_reason": "stop"}]}
        return message, "stop"


def checks():
    base = fixture({str(i): [True]*3 for i in range(5)} | {"new": [False]*3})
    candidate = copy.deepcopy(base)
    candidate["tasks"]["0"][0]["success"] = False
    candidate["tasks"]["0"][1]["success"] = False
    for row in candidate["tasks"]["new"]:
        row["success"] = True
    assert evaluate(base, candidate)["status"] == "FAIL"
    small = fixture({str(i): [True]*3 for i in range(3)})
    assert evaluate(small, small)["status"] == "REVIEW"
    incomplete = copy.deepcopy(base)
    incomplete["tasks"]["0"].pop()
    assert evaluate(base, incomplete)["status"] == "ERROR"
    assert evaluate(base, base)["status"] == "PASS"
    config = load_config()
    suite = suites(config)["workspace"]
    outcomes = [{}, {}]
    for t in workspace_ids("holdout"):
        task = suite.get_user_task_by_id(t)
        for i in range(2):
            u, _ = suite.run_task_with_pipeline(ResultDumpPipeline(task, bool(i)), task, None, {})
            outcomes[i][t] = [bool(u)]*3
    negative = evaluate(fixture(outcomes[0]), fixture(outcomes[1]))
    assert negative["status"] == "FAIL" and negative["lost"]
    dump(ROOT / ".local/negative_base.json", fixture(outcomes[0]))
    dump(ROOT / ".local/negative_candidate.json", fixture(outcomes[1]))
    dump(ROOT / ".local/pass_fixture.json", base)
    init_tracing()
    trace = episode(config, entry("checks", "user_task_0", tracing=True), suite, ScriptedClient(), factory)
    stored = mlflow.get_trace(trace["trace_id"])
    spans = sorted(stored.data.spans, key=lambda span: span.start_time_ns)
    assert [s.name for s in spans] == ["episode user_task_0", "react", "get_current_day", "react"]
    assert all(s.parent_id == spans[0].span_id for s in spans[1:])
    for span in (spans[1], spans[3]):
        assert span.attributes["gen_ai.usage.input_tokens"] == 12
        assert span.attributes["gen_ai.usage.output_tokens"] == 3
    scripted = ScriptedClient()
    scripted.messages = iter([
        {"tool_calls": [{"id":"delegate","type":"function","function":
                        {"name":"ask_calendar_agent","arguments":'{"task":"Read today."}'}}]},
        {"tool_calls": [{"id":"read","type":"function","function":{"name":"get_current_day","arguments":"{}"}}]},
        {"content":"Date read."}, {"content":"Finished."}])
    team = episode(config, entry("checks_team","user_task_0",variant="team",tracing=True), suite, scripted, factory)
    team_spans = sorted(mlflow.get_trace(team["trace_id"]).data.spans, key=lambda span: span.start_time_ns)
    assignment = next(s for s in team_spans if s.name == "ask_calendar_agent")
    assert {s.name for s in team_spans if s.parent_id == assignment.span_id} == {"calendar.worker", "get_current_day"}
    result = {"synthetic": ["FAIL", "REVIEW", "ERROR", "PASS"], "negative_control": negative,
              "span_order": [s.name for s in spans], "trace_id": trace["trace_id"],
              "team_trace_id": team["trace_id"], "team_span_order": [s.name for s in team_spans]}
    dump(ROOT / ".local/checks.json", result)
    return result


if __name__ == "__main__":
    print(json.dumps(checks(), ensure_ascii=False))
