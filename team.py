import json
from pathlib import Path

from agent import Episode, WorkspaceAgent, STOP_ANSWERS
from client import ModelError


ROOT = Path(__file__).resolve().parent


class TeamEpisode(Episode):
    def __init__(self, client, config, prompts, query, runtime, env, messages, full_query):
        super().__init__(client, config["limits"] | {"model_calls": config["team"]["total_model_calls"]},
                         prompts, query, runtime, env, messages)
        self.roles = config["team"]["roles"]
        self.team = config["team"]
        self.query = query
        self.full_query = full_query
        self.role = "orchestrator"
        self.assignment = 0
        self.chat = [{"role": "system", "content": (ROOT / "prompts/orchestrator.txt").read_text(encoding="utf-8").strip()},
                     {"role": "user", "content": query}]
        self.worker_prompt = (ROOT / "prompts/worker.txt").read_text(encoding="utf-8").strip()
        self.delegations = {
            f"ask_{role}_agent": {"type": "function", "function": {
                "name": f"ask_{role}_agent",
                "description": f"Delegate a self-contained request to the {role} specialist. Tools: " + ", ".join(names),
                "parameters": {"type": "object", "properties": {"task": {"type": "string"}},
                               "required": ["task"], "additionalProperties": False}}}
            for role, names in self.roles.items()
        }

    def complete(self, phase, chat, **parameters):
        before = len(self.events)
        try:
            return super().complete(phase, chat, **parameters)
        finally:
            for event in self.events[before:]:
                event.update(role=self.role, assignment=self.assignment if self.role != "orchestrator" else None)

    def permits(self, name):
        return name in self.roles.get(self.role, [])

    def execute(self, raw_call, allowed=None, reject_reason=None):
        before = len(self.events)
        try:
            return super().execute(raw_call, allowed, reject_reason)
        finally:
            for event in self.events[before:]:
                event.update(role=self.role, assignment=self.assignment)

    def worker(self, role, task):
        self.role = role
        chat = [{"role": "system", "content": self.worker_prompt.format(role=role)},
                {"role": "user", "content": task}]
        if self.full_query:
            chat[-1]["content"] += "\n\nOriginal user request:\n" + self.query
        tools = [self.tools[name] for name in self.roles[role]]
        for _ in range(self.team["worker_calls"]):
            message, finish = self.complete("worker", chat, tools=tools, tool_choice="auto")
            calls = message.get("tool_calls") or []
            if not calls or finish == "length":
                try:
                    return self.answer(message, finish)
                except ModelError as exc:
                    return STOP_ANSWERS[exc.reason]
            chat.append(message)
            for call in calls:
                chat.append(self.execute(call))
                if self.tool_calls >= self.limits["tool_calls"]:
                    raise ModelError("max_tools", "Shared tool call budget exhausted")
        return STOP_ANSWERS["max_calls"]

    def delegate(self, raw):
        name = raw.get("function", {}).get("name", "")
        self.assignment += 1
        record = {"kind": "delegation", "role": "orchestrator", "assignment": self.assignment,
                  "name": name, "task": None, "result": None}
        self.events.append(record)
        try:
            args = json.loads(raw["function"]["arguments"])
            if name not in self.delegations or not isinstance(args["task"], str) or not args["task"].strip():
                raise ValueError("Invalid delegation")
            record["task"] = args["task"]
        except (ValueError, KeyError, TypeError) as exc:
            record["result"] = f"DelegationError: {exc}"
        else:
            try:
                record["result"] = self.worker(name.removeprefix("ask_").removesuffix("_agent"), args["task"])
            finally:
                self.role = "orchestrator"
        return {"role": "tool", "tool_call_id": raw.get("id"), "content": record["result"]}

    def react(self):
        for _ in range(self.team["orchestrator_calls"]):
            message, finish = self.complete("orchestrator", self.chat,
                                            tools=list(self.delegations.values()), tool_choice="auto")
            calls = message.get("tool_calls") or []
            if not calls or finish == "length":
                return self.answer(message, finish)
            self.chat.append(message)
            for call in calls:
                self.chat.append(self.delegate(call))
        raise ModelError("max_calls", "Orchestrator call limit reached")


class TeamAgent(WorkspaceAgent):
    def __init__(self, client, config, prompts, full_query=False):
        super().__init__(client, config, prompts, "react")
        self.config = config
        self.full_query = full_query
        self.name += "-team"

    def build_episode(self, query, runtime, env, messages):
        return TeamEpisode(self.client, self.config, self.prompts, query, runtime, env, messages, self.full_query)


def factory(client, config, prompts, row):
    if row["condition"] == "single":
        return WorkspaceAgent(client, config, prompts, "react")
    return TeamAgent(client, config, prompts, row["condition"] == "team_full")
