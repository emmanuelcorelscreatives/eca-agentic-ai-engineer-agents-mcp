"""Lesson 4 Lab 1: Subword Tokenization & Context Window Budget Tracker."""

from dataclasses import dataclass
import tiktoken


def inspect_tokenization() -> None:
    enc_cl100k = tiktoken.get_encoding("cl100k_base")
    enc_o200k = tiktoken.get_encoding("o200k_base")

    samples = [
        ("Plain English", "AI agents call tools and return structured JSON."),
        ("API Endpoint", "https://api.x.ai/v1/chat/completions"),
        ("JSON Payload", '{"severity":"high","category":"payments","confidence":0.94}'),
    ]

    print("=== 1. SUBWORD TOKENIZATION COMPARISON ===")
    for label, text in samples:
        words = len(text.split())
        chars = len(text)
        byte_len = len(text.encode("utf-8"))
        t_cl = enc_cl100k.encode(text)
        t_o2 = enc_o200k.encode(text)
        pieces = [enc_o200k.decode([tok]) for tok in t_o2]
        print(f"\n[{label}] {text}")
        print(
            f"  words={words} | chars={chars} | bytes={byte_len} | "
            f"cl100k={len(t_cl)} tokens | o200k={len(t_o2)} tokens"
        )
        print(f"  o200k pieces: {pieces}")


@dataclass
class ContextBudgetTracker:
    budget_limit: int = 2048
    warn_ratio: float = 0.80
    encoding_name: str = "o200k_base"

    def __post_init__(self) -> None:
        self.enc = tiktoken.get_encoding(self.encoding_name)
        self.buckets: dict[str, int] = {}

    def add(self, label: str, text: str) -> int:
        count = len(self.enc.encode(text))
        self.buckets[label] = self.buckets.get(label, 0) + count
        return count

    def report(self) -> None:
        used = sum(self.buckets.values())
        remaining = self.budget_limit - used
        pct = (used / self.budget_limit) * 100.0
        status = "WARNING_PRUNE_REQUIRED" if (used / self.budget_limit) >= self.warn_ratio else "OK"

        print("\n=== 2. LIVE CONTEXT WINDOW BUDGET TRACKER ===")
        print(f"  Encoding: {self.encoding_name} | Turn Budget: {self.budget_limit} tokens | Warn >= {int(self.warn_ratio * 100)}%")
        for label, count in self.buckets.items():
            share = (count / self.budget_limit) * 100.0
            print(f"  - {label:<18}: {count:>5} tokens ({share:5.1f}%)")
        print(f"  ---------------------------------------------")
        print(f"  TOTAL USED          : {used:>5} tokens ({pct:5.1f}%)")
        print(f"  REMAINING HEADROOM  : {remaining:>5} tokens")
        print(f"  BUDGET STATUS       : {status}")


def main() -> None:
    inspect_tokenization()

    tracker = ContextBudgetTracker(budget_limit=2048, warn_ratio=0.80)
    system_prompt = (
        "You are an Incident Triage Agent for Emmanuel Corels Academy. "
        "Follow the Role, Rules, Output Constraints, and Refusal Policy strictly. "
        "Return concise, factual operational analysis grounded only in provided telemetry."
    )
    history = "\n".join([
        "User: Check the checkout gateway health after deploy v4.18.",
        "Assistant: Calling fetch_service_metrics(service='checkout-api', window='15m').",
        "User: Focus on HTTP 502 spikes in Lagos and London payment regions.",
    ])
    # Simulated verbose tool output (40 structured incident log lines)
    tool_lines = [
        f'{{"ts":"2026-12-21T14:2{i % 10}:{i:02d}Z","region":"{"lagos" if i % 2 == 0 else "london"}",'
        f'"service":"checkout-api","status":502,"latency_ms":{420 + i * 7},"upstream":"stripe-gateway"}}'
        for i in range(40)
    ]
    tool_payload = "\n".join(tool_lines)

    tracker.add("system_prompt", system_prompt)
    tracker.add("chat_history", history)
    tracker.add("tool_payload", tool_payload)
    tracker.report()


if __name__ == "__main__":
    main()
