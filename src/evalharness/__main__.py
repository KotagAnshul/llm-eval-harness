"""Command-line entry point.

    python -m evalharness run --agent rag --prompt v2 --backend mock
"""

from __future__ import annotations

import argparse
import sys

from .agent import Agent
from .golden import load_golden
from .kb import load_kb
from .models import get_backend
from .prompts import PROMPTS, get_prompt
from .retrieval import BM25Retriever
from .runner import run_eval, save_run
from .scoring import Scorer


def build_agent(agent: str, prompt: str, backend: str, k: int, docs) -> Agent:
    retriever = BM25Retriever.from_kb(docs) if agent == "rag" else None
    return Agent(get_backend(backend), get_prompt(prompt), retriever=retriever, k=k)


def cmd_run(args: argparse.Namespace) -> int:
    docs = load_kb()
    cases = load_golden(kb_ids=set(docs))
    if args.limit:
        cases = cases[: args.limit]
    agent = build_agent(args.agent, args.prompt, args.backend, args.k, docs)
    result = run_eval(agent, cases, Scorer(docs), name=args.name)
    run_dir = save_run(result, args.out)
    s = result.summary
    print(f"{result.config.name}: accuracy {s['accuracy']:.1%}, hallucination "
          f"{s['hallucination_rate']:.1%}, refusal correctness {s['refusal_correctness']:.1%}, "
          f"latency p50 {s['latency_p50_s']:.2f}s / p95 {s['latency_p95_s']:.2f}s")
    print(f"saved to {run_dir}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="evalharness", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="evaluate one configuration on the golden set")
    run.add_argument("--agent", choices=["rag", "no_rag"], default="rag")
    run.add_argument("--prompt", choices=sorted(PROMPTS), default="v2")
    run.add_argument("--backend", default="mock")
    run.add_argument("--k", type=int, default=4, help="chunks retrieved per question (rag only)")
    run.add_argument("--name", help="run folder name (default: <agent>-<prompt>-<backend>)")
    run.add_argument("--out", default="results", help="results directory")
    run.add_argument("--limit", type=int, help="only run the first N cases (smoke tests)")
    run.set_defaults(func=cmd_run)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
