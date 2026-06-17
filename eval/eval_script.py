from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import random
import re
import sys
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List

EVAL_DIR = Path(__file__).resolve().parent
ROOT_DIR = EVAL_DIR.parent
if ROOT_DIR.name == "app" or Path("/.dockerenv").exists():
    AGENT_SRC_DIR = ROOT_DIR / "src"
else:
    AGENT_SRC_DIR = ROOT_DIR / "services" / "agent-runner" / "src"

if str(AGENT_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(AGENT_SRC_DIR))
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


from src.agent_loop import AgentLoop
from src.llm_client import get_llm_provider
from src.mcp_client import MCPClient

try:
    from src.config import AgentConfig  # Исправлен импорт конфига из src
except Exception:
    AgentConfig = None  

logger = logging.getLogger("eval")

RESULTS_JSON = EVAL_DIR / "results.json"
RESULTS_MD = EVAL_DIR / "results.md"
PLOTS_DIR = EVAL_DIR / "plots"
TRACES_DIR = EVAL_DIR / "traces"


def slugify(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "_", value)
    return value.strip("_") or "agent"


def safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except Exception:
        return default


def setup_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
        force=True,
    )


def load_default_model(provider: str) -> str:
    env_key = f"{provider.upper()}_MODEL"
    env_value = os.getenv(env_key, "").strip()
    if env_value:
        return env_value

    if provider == "dummy":
        return "dummy"
    if provider == "openai":
        return os.getenv("LLM_MODEL", "gpt-4o-mini")
    if provider in {"gigachat", "giga", "giga_chat"}:
        return os.getenv("GIGACHAT_MODEL", "GigaChat-2-Max")

    return os.getenv("LLM_MODEL", "gpt-4o-mini")


def build_agent_config(provider: str, model: str, openai_api_base: str, gigachat_credentials: str) -> Any:
    if AgentConfig is None:
        class _FallbackConfig:
            pass

        cfg = _FallbackConfig()
        cfg.mcp_server_url = os.getenv("MCP_SERVER_URL", "http://mcp-server:5001")
        cfg.llm_provider = provider
        cfg.llm_model = model
        cfg.openai_api_key = os.getenv("OPENAI_API_KEY", "")
        cfg.openai_api_base = openai_api_base
        cfg.gigachat_credentials = gigachat_credentials
        cfg.max_steps = int(os.getenv("MAX_STEPS", "200"))
        cfg.max_tokens = int(os.getenv("MAX_TOKENS", "5000"))
        cfg.retry_attempts = int(os.getenv("RETRY_ATTEMPTS", "2"))
        cfg.retry_backoff = float(os.getenv("RETRY_BACKOFF", "1.0"))
        cfg.log_level = os.getenv("LOG_LEVEL", "INFO")
        cfg.log_file = os.getenv("LOG_FILE", "agent.log")
        return cfg

    try:
        cfg = AgentConfig()
    except TypeError:
        cfg = AgentConfig(  
            llm_provider=provider,
            llm_model=model,
            openai_api_base=openai_api_base,
            gigachat_credentials=gigachat_credentials,
        )

    setattr(cfg, "mcp_server_url", os.getenv("MCP_SERVER_URL", getattr(cfg, "mcp_server_url", "http://mcp-server:5001")))
    setattr(cfg, "llm_provider", provider)
    setattr(cfg, "llm_model", model)
    setattr(cfg, "openai_api_base", openai_api_base)
    setattr(cfg, "gigachat_credentials", gigachat_credentials)

    for key, default in [
        ("max_steps", int(os.getenv("MAX_STEPS", "200"))),
        ("max_tokens", int(os.getenv("MAX_TOKENS", "5000"))),
        ("retry_attempts", int(os.getenv("RETRY_ATTEMPTS", "2"))),
        ("retry_backoff", float(os.getenv("RETRY_BACKOFF", "1.0"))),
        ("log_file", os.getenv("LOG_FILE", "agent.log")),
        ("log_level", os.getenv("LOG_LEVEL", "INFO")),
        ("openai_api_key", os.getenv("OPENAI_API_KEY", "")),
    ]:
        if not hasattr(cfg, key):
            setattr(cfg, key, default)

    return cfg


def extract_stats(stats: Any) -> Dict[str, Any]:
    if hasattr(stats, "__dataclass_fields__"):
        payload = asdict(stats)
    elif isinstance(stats, dict):
        payload = dict(stats)
    else:
        payload = {}
        for key in ["steps", "tokens_used", "victory", "final_hp", "final_sin", "rooms_cleared", "tool_calls", "errors"]:
            if hasattr(stats, key):
                payload[key] = getattr(stats, key)

    rooms = safe_int(payload.get("rooms_cleared", 0), 0)
    payload["rooms_cleared"] = rooms
    payload["bosses_defeated"] = rooms // 3
    payload["steps"] = safe_int(payload.get("steps", 0), 0)
    payload["tokens_used"] = safe_int(payload.get("tokens_used", 0), 0)
    payload["final_hp"] = safe_int(payload.get("final_hp", 0), 0)
    payload["final_sin"] = safe_int(payload.get("final_sin", 0), 0)
    payload["tool_calls"] = safe_int(payload.get("tool_calls", 0), 0)
    payload["errors"] = safe_int(payload.get("errors", 0), 0)
    payload["victory"] = bool(payload.get("victory", False))
    return payload


async def init_mcp_client(cfg: Any) -> Any:
    client = MCPClient(cfg.mcp_server_url)

    if hasattr(client, "connect"):
        maybe = client.connect()
        if asyncio.iscoroutine(maybe):
            await maybe

    if hasattr(client, "initialize"):
        try:
            maybe = client.initialize()
            if asyncio.iscoroutine(maybe):
                await maybe
        except Exception:
            logger.exception("MCP initialize failed; continuing anyway")

    return client


async def close_mcp_client(client: Any) -> None:
    if client is None:
        return
    close = getattr(client, "close", None)
    if close is None:
        return
    try:
        maybe = close()
        if asyncio.iscoroutine(maybe):
            await maybe
    except Exception:
        logger.exception("Failed to close MCP client cleanly")


def create_llm_client(cfg: Any) -> Any:
    return get_llm_provider(
        cfg.llm_provider,
        openai_api_key=getattr(cfg, "openai_api_key", ""),
        openai_api_base=getattr(cfg, "openai_api_base", ""),
        gigachat_credentials=getattr(cfg, "gigachat_credentials", ""),
        llm_model=getattr(cfg, "llm_model", ""),
    )


async def run_single_session(agent_name: str, cfg: Any, seed: int, run_index: int) -> Dict[str, Any]:
    random.seed(seed)
    client = None

    try:
        client = await init_mcp_client(cfg)
        llm_client = create_llm_client(cfg)

        agent_loop = AgentLoop(
            mcp_client=client,
            llm_client=llm_client,
            max_steps=cfg.max_steps,
            max_tokens=cfg.max_tokens,
            retry_attempts=cfg.retry_attempts,
            retry_backoff=cfg.retry_backoff,
        )

        # Выполняем синхронный метод run() в отдельном потоке, 
        # чтобы избежать блокировки event loop и RuntimeError
        stats = await agent_loop.run()

        summary = extract_stats(stats)
        summary["seed"] = seed
        summary["run_index"] = run_index + 1
        summary["provider"] = cfg.llm_provider
        summary["model"] = cfg.llm_model

        trace = getattr(agent_loop, "tool_calls_log", [])
        trace_path = None
        if trace:
            TRACES_DIR.mkdir(parents=True, exist_ok=True)
            trace_path = TRACES_DIR / f"{slugify(agent_name)}_seed_{seed}_run_{run_index + 1}.json"
            with trace_path.open("w", encoding="utf-8") as f:
                json.dump(trace, f, ensure_ascii=False, indent=2)
        summary["trace_path"] = str(trace_path) if trace_path else None

        return summary

    finally:
        await close_mcp_client(client)


def aggregate_runs(agent_name: str, cfg: Any, runs: List[Dict[str, Any]], num_runs: int) -> Dict[str, Any]:
    def avg(key: str) -> float:
        vals = [safe_int(run.get(key, 0), 0) for run in runs]
        return float(mean(vals)) if vals else 0.0

    wins = sum(1 for run in runs if run.get("victory"))
    return {
        "agent_name": agent_name,
        "provider": cfg.llm_provider,
        "model": cfg.llm_model,
        "runs": runs,
        "wins": wins,
        "losses": num_runs - wins,
        "win_rate": wins / num_runs if num_runs else 0.0,
        "avg_steps": avg("steps"),
        "avg_tokens": avg("tokens_used"),
        "avg_final_hp": avg("final_hp"),
        "avg_final_sin": avg("final_sin"),
        "avg_rooms_cleared": avg("rooms_cleared"),
        "avg_bosses_defeated": avg("bosses_defeated"),
        "avg_tool_calls": avg("tool_calls"),
        "avg_errors": avg("errors"),
        "max_rooms_cleared": max((safe_int(run.get("rooms_cleared", 0), 0) for run in runs), default=0),
        "max_bosses_defeated": max((safe_int(run.get("bosses_defeated", 0), 0) for run in runs), default=0),
        "max_final_hp": max((safe_int(run.get("final_hp", 0), 0) for run in runs), default=0),
    }


def make_plots(results: Dict[str, Any]) -> List[str]:
    try:
        import matplotlib.pyplot as plt
    except Exception:
        logger.warning("matplotlib unavailable; skipping plots")
        return []

    PLOTS_DIR.mkdir(parents=True, exist_ok=True)
    agents = list(results["agents"].keys())
    if not agents:
        return []

    metrics = [
        ("win_rate", "Win rate"),
        ("avg_steps", "Average steps"),
        ("avg_tokens", "Average tokens"),
        ("avg_final_hp", "Average final HP"),
        ("avg_rooms_cleared", "Average rooms cleared"),
        ("avg_bosses_defeated", "Average bosses defeated"),
    ]

    fig, axes = plt.subplots(2, 3, figsize=(16, 9))
    axes = axes.flatten()

    for ax, (key, title) in zip(axes, metrics):
        values = [results["agents"][agent][key] for agent in agents]
        ax.bar(agents, values)
        ax.set_title(title)
        ax.tick_params(axis="x", rotation=20)

    fig.tight_layout()
    out_path = PLOTS_DIR / "summary_metrics.png"
    fig.savefig(out_path, dpi=160, bbox_inches="tight")
    plt.close(fig)

    return [f"plots/{out_path.name}"]


def render_markdown(results: Dict[str, Any]) -> str:
    lines: List[str] = []
    lines.append("# Evaluation Results")
    lines.append("")
    lines.append(f"Generated: {results['timestamp']}")
    lines.append(f"Runs per agent: {results['num_runs']}")
    lines.append(f"Seeds: {results['seeds']}")
    lines.append("")

    lines.append("## Summary")
    lines.append("")
    lines.append("| Agent | Provider | Model | Win % | Avg Steps | Avg Tokens | Avg HP | Avg Sin | Avg Rooms | Avg Bosses | Avg Tool Calls | Avg Errors |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")

    for agent_name, agent_data in results["agents"].items():
        lines.append(
            f"| {agent_name} | {agent_data['provider']} | {agent_data['model']} | "
            f"{agent_data['win_rate']:.1%} | "
            f"{agent_data['avg_steps']:.1f} | "
            f"{agent_data['avg_tokens']:.1f} | "
            f"{agent_data['avg_final_hp']:.1f} | "
            f"{agent_data['avg_final_sin']:.1f} | "
            f"{agent_data['avg_rooms_cleared']:.1f} | "
            f"{agent_data['avg_bosses_defeated']:.1f} | "
            f"{agent_data['avg_tool_calls']:.1f} | "
            f"{agent_data['avg_errors']:.1f} |"
        )

    lines.append("")
    lines.append("## Graphs")
    lines.append("")
    for image in results.get("plots", []):
        lines.append(f"![{Path(image).stem}]({image})")

    lines.append("")
    lines.append("## Details by agent")
    lines.append("")
    for agent_name, agent_data in results["agents"].items():
        lines.append(f"### {agent_name}")
        lines.append("")
        lines.append(f"- Provider: {agent_data['provider']}")
        lines.append(f"- Model: {agent_data['model']}")
        lines.append(f"- Wins: {agent_data['wins']}/{results['num_runs']}")
        lines.append(f"- Losses: {agent_data['losses']}")
        lines.append(f"- Win rate: {agent_data['win_rate']:.1%}")
        lines.append(f"- Avg steps: {agent_data['avg_steps']:.2f}")
        lines.append(f"- Avg tokens: {agent_data['avg_tokens']:.2f}")
        lines.append(f"- Avg final HP: {agent_data['avg_final_hp']:.2f}")
        lines.append(f"- Avg final Sin: {agent_data['avg_final_sin']:.2f}")
        lines.append(f"- Avg rooms cleared: {agent_data['avg_rooms_cleared']:.2f}")
        lines.append(f"- Avg bosses defeated: {agent_data['avg_bosses_defeated']:.2f}")
        lines.append(f"- Avg tool calls: {agent_data['avg_tool_calls']:.2f}")
        lines.append(f"- Avg errors: {agent_data['avg_errors']:.2f}")
        lines.append(f"- Max rooms cleared: {agent_data['max_rooms_cleared']}")
        lines.append(f"- Max bosses defeated: {agent_data['max_bosses_defeated']}")
        lines.append("")

        traces = [run for run in agent_data["runs"] if run.get("trace_path")]
        if traces:
            lines.append("Traces:")
            for run in traces:
                lines.append(f"- seed {run['seed']}: `{run['trace_path']}`")
            lines.append("")

    return "\n".join(lines)


async def evaluate_all(agents: List[str], cfg: Any, num_runs: int, seed_base: int) -> Dict[str, Any]:
    results: Dict[str, Any] = {
        "timestamp": datetime.now().isoformat(),
        "num_runs": num_runs,
        "seed_base": seed_base,
        "seeds": [seed_base + i for i in range(num_runs)],
        "agents": {},
    }

    for provider in agents:
        cfg.llm_provider = provider
        if not getattr(cfg, "llm_model", None):
            cfg.llm_model = load_default_model(provider)

        agent_name = provider.capitalize()
        logger.info("Evaluating %s with model=%s", agent_name, cfg.llm_model)

        run_summaries: List[Dict[str, Any]] = []
        for run_index in range(num_runs):
            seed = seed_base + run_index
            try:
                summary = await run_single_session(agent_name, cfg, seed, run_index)
                run_summaries.append(summary)
                logger.info(
                    "Run %s/%s for %s: victory=%s steps=%s tokens=%s hp=%s rooms=%s bosses=%s tool_calls=%s errors=%s",
                    run_index + 1,
                    num_runs,
                    agent_name,
                    summary.get("victory"),
                    summary.get("steps"),
                    summary.get("tokens_used"),
                    summary.get("final_hp"),
                    summary.get("rooms_cleared"),
                    summary.get("bosses_defeated"),
                    summary.get("tool_calls"),
                    summary.get("errors"),
                )
            except Exception as exc:
                logger.exception("Run failed for %s seed=%s: %s", agent_name, seed, exc)
                run_summaries.append(
                    {
                        "seed": seed,
                        "run_index": run_index + 1,
                        "victory": False,
                        "steps": 0,
                        "tokens_used": 0,
                        "final_hp": 0,
                        "final_sin": 0,
                        "rooms_cleared": 0,
                        "bosses_defeated": 0,
                        "tool_calls": 0,
                        "errors": 1,
                        "trace_path": None,
                        "error": str(exc),
                    }
                )

        results["agents"][agent_name] = aggregate_runs(agent_name, cfg, run_summaries, num_runs)

    results["plots"] = make_plots(results)

    RESULTS_JSON.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS_JSON.open("w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    with RESULTS_MD.open("w", encoding="utf-8") as f:
        f.write(render_markdown(results))

    return results


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Painkiller evaluation script")
    parser.add_argument(
        "--provider",
        default=os.getenv("LLM_PROVIDER", "dummy"),
        choices=["dummy", "openai", "gigachat"],
        help="LLM provider to evaluate.",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Model name for the selected provider. Overrides env/default.",
    )
    parser.add_argument(
        "--runs",
        type=int,
        default=int(os.getenv("EVAL_RUNS", "5")),
        help="Runs per agent.",
    )
    parser.add_argument(
        "--seed-base",
        type=int,
        default=int(os.getenv("EVAL_SEED_BASE", "42")),
        help="Base seed; each run uses seed_base + run_index.",
    )
    parser.add_argument(
        "--openai-api-base",
        default=os.getenv("OPENAI_API_BASE", ""),
        help="OpenAI API base URL.",
    )
    parser.add_argument(
        "--gigachat-credentials",
        default=os.getenv("GIGACHAT_CREDENTIALS", ""),
        help="GigaChat credentials.",
    )
    return parser.parse_args()


def build_cfg(args: argparse.Namespace) -> Any:
    model = args.model or load_default_model(args.provider)
    cfg = build_agent_config(
        provider=args.provider,
        model=model,
        openai_api_base=args.openai_api_base,
        gigachat_credentials=args.gigachat_credentials,
    )

    cfg.llm_provider = args.provider
    cfg.llm_model = model
    cfg.openai_api_base = args.openai_api_base
    cfg.gigachat_credentials = args.gigachat_credentials
    return cfg


def main() -> int:
    args = parse_args()
    cfg = build_cfg(args)
    setup_logging(getattr(cfg, "log_level", os.getenv("LOG_LEVEL", "INFO")))

    logger.info("=== Evaluation started ===")
    logger.info("Provider: %s", args.provider)
    logger.info("Model: %s", cfg.llm_model)
    logger.info("Runs per agent: %s", args.runs)
    logger.info("Seed base: %s", args.seed_base)
    logger.info("MCP server URL: %s", cfg.mcp_server_url)

    try:
        results = asyncio.run(evaluate_all([args.provider], cfg, args.runs, args.seed_base))
    except KeyboardInterrupt:
        logger.warning("Interrupted by user")
        return 130
    except Exception as exc:
        logger.exception("Evaluation failed: %s", exc)
        return 1

    logger.info("Results saved to %s", RESULTS_JSON)
    logger.info("Report saved to %s", RESULTS_MD)
    if results.get("plots"):
        logger.info("Plots: %s", ", ".join(results["plots"]))
    logger.info("=== Evaluation finished ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())