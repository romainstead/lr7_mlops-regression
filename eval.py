import argparse
from pathlib import Path

from agent import openai_tool
from data_io import ROOT, load_config
from evaluate import digest, dump, entry, git, latest, read, rows_from, run_series, suites, workspace_ids
from tracing import episode, factory, init_tracing


VERSIONS = {
    "base": "base", "aa": "base", "candidate": "truncate", "repair": "repair",
    "second": "no_parameter_descriptions",
}


def schedule(name, repeats):
    if name == "dev":
        rows = []
        for i, t in enumerate(workspace_ids("dev")):
            pair = [entry("trace_on", t, tracing=True), entry("trace_off", t, tracing=False)]
            rows.extend(pair if i % 2 == 0 else pair[::-1])
        return rows
    if name == "team_dev":
        return [entry("team_dev", t, variant="team", tracing=True) for t in workspace_ids("dev")]
    return [entry(name, t, i, variant=VERSIONS[name], tracing=True)
            for t in workspace_ids("holdout") for i in range(repeats)]


def summary(directory, name):
    config = load_config()
    metadata = read(directory / "metadata.json")
    rows = rows_from(directory)
    tools = [openai_tool(f) for f in suites(config)["workspace"].tools]
    variant = VERSIONS[name]
    if variant == "no_parameter_descriptions":
        for tool in tools:
            for parameter in tool["function"]["parameters"].get("properties", {}).values():
                parameter.pop("description", None)
    version_manifest = {"commit": metadata["commit"], "variant": variant,
                        "prompts": {k: v for k, v in metadata["sha256"].items() if k.startswith("prompts/")},
                        "config_sha256": digest(config | {"variant": variant}),
                        "tools_sha256": digest(tools), "model": config["llm"],
                        "server": metadata["server_properties"], "benchmark": config["benchmark"],
                        "data_sha256": metadata["data_sha256"]}
    destination = ROOT / "eval" / name
    dump(destination / "manifest.json", version_manifest)
    tasks = {}
    for r in rows:
        record = {k: r[k] for k in ("repeat", "success", "model_calls", "tool_calls", "input_tokens",
                  "output_tokens", "total_tokens", "max_input_tokens", "elapsed_s", "tool_errors", "stop_reason", "trace_id")}
        record["trace"] = f"../../runs/{directory.name}/{r['trace']}"
        tasks.setdefault(r["task_id"], []).append(record)
    check_path = ROOT / ".local/checks.json"
    check_result = read(check_path) if check_path.exists() else {}
    checks_passed = (check_result.get("synthetic") == ["FAIL", "REVIEW", "ERROR", "PASS"]
                     and check_result.get("negative_control", {}).get("status") == "FAIL"
                     and bool(check_result.get("team_trace_id")))
    result = {"version": name, "manifest": f"eval/{name}/manifest.json", "manifest_sha256": digest(version_manifest),
              "run_id": directory.name, "benchmark": config["benchmark"], "data_sha256": metadata["data_sha256"],
              "tasks": tasks, "checks_passed": checks_passed,
              "checks_sha256": digest(check_result) if check_result else None}
    dump(destination / "summary.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", choices=("dev", "team_dev", *VERSIONS), required=True)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--resume", type=Path)
    args = parser.parse_args()
    if args.version != "dev" and args.runs != 3:
        parser.error("Final regression summaries require exactly three runs")
    init_tracing()
    directory = run_series("lr7", args.version, schedule(args.version, args.runs), load_config(),
                           factory=factory, resume=args.resume, episode_fn=episode)
    if args.version not in ("dev", "team_dev"):
        summary(directory, args.version)
    print(directory)
