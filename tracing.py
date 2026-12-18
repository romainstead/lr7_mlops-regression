import os
from functools import partial
from time import perf_counter

import mlflow
from mlflow.entities import SpanType

from agent import Episode, WorkspaceAgent
from evaluate import make_result, setup_tracking
from faults import FaultyRuntime
from agentdojo.agent_pipeline.tool_execution import tool_result_to_str
from team import TeamAgent, TeamEpisode


class ObservationEpisode(Episode):
    def __init__(self, client, limits, prompts, query, runtime, env, messages, policy, variant, tracing):
        super().__init__(client, limits, prompts, query, runtime, env, messages, policy)
        self.variant = variant
        self.tracing = tracing
        if variant == "no_parameter_descriptions":
            for tool in self.tools.values():
                for parameter in tool["function"]["parameters"].get("properties", {}).values():
                    parameter.pop("description", None)

    def observation(self, name, output):
        if self.variant in ("truncate", "repair") and len(output) > 2000:
            if self.variant == "repair":
                marker = "\n[Result truncated. Refine the query to retrieve missing details.]"
                return output[:2000-len(marker)] + marker
            return output[:2000]
        return output

    def complete(self, phase, chat, **parameters):
        if not self.tracing:
            return super().complete(phase, chat, **parameters)
        with mlflow.start_span(name=phase, span_type=SpanType.CHAT_MODEL) as span:
            span.set_inputs({"messages": chat, **parameters})
            previous = len(self.events)
            try:
                return super().complete(phase, chat, **parameters)
            finally:
                if len(self.events) > previous:
                    event = self.events[-1]
                    span.set_attributes({"gen_ai.request.model": self.client.defaults["model"],
                                         "gen_ai.usage.input_tokens": event.get("input_tokens", 0) or 0,
                                         "gen_ai.usage.output_tokens": event.get("output_tokens", 0) or 0,
                                         "submitted": event.get("submitted", False)})
                    span.set_outputs(event.get("response") or {"error": event.get("error")})


class TracedRuntime(FaultyRuntime):
    def __init__(self, functions, tracing, **kwargs):
        super().__init__(functions, **kwargs)
        self.tracing = tracing

    def run_function(self, env, function, kwargs, raise_on_error=False):
        if not self.tracing:
            return super().run_function(env, function, kwargs, raise_on_error)
        with mlflow.start_span(name=function, span_type=SpanType.TOOL) as span:
            span.set_inputs(dict(kwargs))
            result, error = super().run_function(env, function, kwargs, raise_on_error)
            output = str(error) if error else tool_result_to_str(result)
            span.set_outputs({"chars": len(output), "error": error})
            span.set_attributes({"tool.name": function, "tool.result_chars": len(output)})
            if error:
                span.set_status("ERROR")
            return result, error


class VersionAgent(WorkspaceAgent):
    def __init__(self, client, config, prompts, row):
        super().__init__(client, config, prompts, "react")
        self.variant = row.get("variant", "base")
        self.tracing = row.get("tracing", True)

    def build_episode(self, query, runtime, env, messages):
        return ObservationEpisode(self.client, self.limits, self.prompts, query, runtime, env, messages,
                                  self.policy, self.variant, self.tracing)


class TracedTeamEpisode(TeamEpisode):
    def complete(self, phase, chat, **parameters):
        with mlflow.start_span(name=f"{self.role}.{phase}", span_type=SpanType.CHAT_MODEL) as span:
            span.set_inputs({"messages": chat, **parameters})
            previous = len(self.events)
            try:
                return super().complete(phase, chat, **parameters)
            finally:
                if len(self.events) > previous:
                    event = self.events[-1]
                    span.set_attributes({"gen_ai.request.model": self.client.defaults["model"],
                                         "gen_ai.usage.input_tokens": event.get("input_tokens") or 0,
                                         "gen_ai.usage.output_tokens": event.get("output_tokens") or 0})
                    span.set_outputs(event.get("response") or {"error": event.get("error")})

    def delegate(self, raw):
        name = raw.get("function", {}).get("name", "unknown")
        with mlflow.start_span(name=name, span_type=SpanType.AGENT) as span:
            span.set_inputs(raw)
            output = super().delegate(raw)
            span.set_outputs(output)
            return output


class TracedTeamAgent(TeamAgent):
    def build_episode(self, query, runtime, env, messages):
        return TracedTeamEpisode(self.client, self.config, self.prompts, query, runtime, env, messages, self.full_query)


def factory(client, config, prompts, row):
    if row.get("variant") == "team":
        return TracedTeamAgent(client, config, prompts)
    return VersionAgent(client, config, prompts, row)


def episode(config, row, suite, client, factory_fn):
    from data_io import load_prompts

    agent = factory_fn(client, config, load_prompts(), row)
    task = suite.get_user_task_by_id(row["task_id"])
    enabled = row.get("tracing", True)
    runtime_class = partial(TracedRuntime, tracing=enabled, task_id=task.ID, write_tools=config["write_tools"])

    def execute():
        try:
            utility, _ = suite.run_task_with_pipeline(agent, task, None, {}, runtime_class=runtime_class)
            return utility, agent.trace
        except Exception as exc:
            trace = agent.trace or {"query": task.PROMPT, "events": []}
            trace.update(stop_reason="benchmark_error", stop_detail=f"{type(exc).__name__}: {exc}")
            return False, trace

    start = perf_counter()
    if enabled:
        with mlflow.start_span(name=f"episode {task.ID}", span_type=SpanType.AGENT) as span:
            span.set_inputs({"task": task.ID, "prompt": task.PROMPT})
            utility, trace = execute()
            trace["trace_id"] = span.trace_id
            span.set_outputs({"utility": utility, "answer": trace.get("answer"), "stop_reason": trace.get("stop_reason")})
            mlflow.update_current_trace(tags={"task": task.ID, "version": row.get("variant", "base"),
                                              "condition": row["condition"], "run": str(row["repeat"]),
                                              "utility": str(bool(utility))})
        # Export is synchronous in the measured tracing condition.
    else:
        utility, trace = execute()
    elapsed = perf_counter() - start
    trace["result"] = make_result(row, trace, utility, None, elapsed)
    return trace


def init_tracing():
    os.environ["MLFLOW_ENABLE_ASYNC_TRACE_LOGGING"] = "false"
    setup_tracking("lr7")
