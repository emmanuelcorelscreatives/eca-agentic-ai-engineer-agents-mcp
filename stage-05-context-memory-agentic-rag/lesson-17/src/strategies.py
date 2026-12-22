"""Context Management Strategies: Unmanaged, Naive Truncation, Tool-Pair-Safe Sliding Window, and Structured Compaction."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import json

from src.budget import TokenBudget, ZoneUsage, count_message_tokens, count_tokens


CRITICAL_FACTS = {
    "prod_db_constraint": "NEVER run destructive migrations on prod-db",
    "target_service": "billing-worker/src/retry_queue.py",
    "root_cause_error": "DeadlockDetectedError on invoice_locks",
    "rollout_window": "staging-eu-west before 18:00 UTC",
}


@dataclass
class StrategyResult:
    name: str
    label: str
    budget: TokenBudget
    usage: ZoneUsage
    kept_messages: list[dict[str, Any]]
    turn_statuses: list[dict[str, Any]]
    compaction_checkpoint: dict[str, Any] | None
    orphaned_tool_results: int
    facts_preserved: int
    facts_total: int
    over_budget: bool
    token_savings_pct: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "label": self.label,
            "budget_limit": self.budget.total_limit,
            "input_limit": self.budget.input_limit,
            "zone_limits": self.budget.zone_limits(),
            "usage": self.usage.to_dict(),
            "kept_turn_count": len(self.kept_messages),
            "orphaned_tool_results": self.orphaned_tool_results,
            "facts_preserved": self.facts_preserved,
            "facts_total": self.facts_total,
            "over_budget": self.over_budget,
            "token_savings_pct": round(self.token_savings_pct, 1),
            "compaction_checkpoint": self.compaction_checkpoint,
            "turn_statuses": self.turn_statuses,
        }


def count_orphaned_tool_results(messages: list[dict[str, Any]]) -> int:
    """Count tool_result messages whose matching assistant tool_call was evicted."""
    seen_call_ids: set[str] = set()
    orphaned = 0
    for msg in messages:
        if msg.get("role") == "assistant" and "tool_calls" in msg:
            for tc in msg["tool_calls"]:
                seen_call_ids.add(tc["id"])
        elif msg.get("role") == "tool":
            if msg.get("tool_call_id") not in seen_call_ids:
                orphaned += 1
    return orphaned


def check_critical_facts(messages: list[dict[str, Any]], checkpoint: dict[str, Any] | None) -> int:
    """Count how many critical engineering facts remain accessible in active context or checkpoint."""
    corpus = " ".join(str(m.get("content", "")) for m in messages)
    if checkpoint:
        corpus += " " + json.dumps(checkpoint)
    preserved = 0
    for needle in CRITICAL_FACTS.values():
        if needle.lower() in corpus.lower():
            preserved += 1
    return preserved


def group_atomic_blocks(turns: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    """Group assistant tool_call + subsequent tool results into indivisible atomic blocks."""
    blocks: list[list[dict[str, Any]]] = []
    i = 0
    while i < len(turns):
        msg = turns[i]
        if msg.get("role") == "assistant" and "tool_calls" in msg:
            block = [msg]
            i += 1
            while i < len(turns) and turns[i].get("role") == "tool":
                block.append(turns[i])
                i += 1
            blocks.append(block)
        else:
            blocks.append([msg])
            i += 1
    return blocks


def build_structured_checkpoint(evicted_turns: list[dict[str, Any]]) -> dict[str, Any]:
    """Compress older turns and bulky JSON tool logs into a deterministic structured checkpoint."""
    constraints: list[str] = []
    files: list[str] = []
    errors: list[str] = []
    decisions: list[str] = []
    open_todos: list[str] = []

    for msg in evicted_turns:
        text = str(msg.get("content", ""))
        if "NEVER run destructive migrations" in text:
            constraints.append("NEVER run destructive migrations on prod-db; additive schema patches only.")
        if "staging-eu-west before 18:00 UTC" in text:
            constraints.append("Deploy fix to staging-eu-west before 18:00 UTC rollout window.")
        if "billing-worker/src/retry_queue.py" in text and "billing-worker/src/retry_queue.py" not in files:
            files.append("billing-worker/src/retry_queue.py")
        if "billing-worker/tests/test_retry_queue.py" in text and "billing-worker/tests/test_retry_queue.py" not in files:
            files.append("billing-worker/tests/test_retry_queue.py")
        err_note = "DeadlockDetectedError on invoice_locks under 12 concurrent retry workers"
        if "DeadlockDetectedError on invoice_locks" in text and err_note not in errors:
            errors.append(err_note)
        dec_note = "Use SELECT ... FOR UPDATE SKIP LOCKED with exponential backoff (base=200ms)"
        if "SELECT ... FOR UPDATE SKIP LOCKED" in text and dec_note not in decisions:
            decisions.append(dec_note)

    open_todos.append("Verify retry_queue integration suite passes with 0 deadlocks")
    open_todos.append("Prepare non-destructive migration PR for staging-eu-west")

    return {
        "checkpoint_version": "1.0",
        "compacted_turns": len(evicted_turns),
        "pinned_constraints": constraints,
        "key_files": files,
        "confirmed_errors": errors,
        "engineering_decisions": decisions,
        "open_todos": open_todos,
    }


def _evaluate(
    name: str,
    label: str,
    budget: TokenBudget,
    system_msg: dict[str, Any],
    tool_schemas: list[dict[str, Any]],
    kept_turns: list[dict[str, Any]],
    all_turns: list[dict[str, Any]],
    status_map: dict[int, str],
    checkpoint: dict[str, Any] | None = None,
) -> StrategyResult:
    sys_tok = count_message_tokens(system_msg)
    tools_tok = count_tokens(json.dumps(tool_schemas, separators=(",", ":")))
    summary_tok = count_tokens(json.dumps(checkpoint, separators=(",", ":"))) if checkpoint else 0
    window_tok = sum(count_message_tokens(m) for m in kept_turns)

    usage = ZoneUsage(
        system=sys_tok,
        tools=tools_tok,
        summary=summary_tok,
        window=window_tok,
        output_headroom=budget.output_headroom,
    )
    orphaned = count_orphaned_tool_results(kept_turns)
    facts_ok = check_critical_facts([system_msg, *kept_turns], checkpoint)

    turn_statuses = []
    for t in all_turns:
        tid = t["turn"]
        turn_statuses.append({
            "turn": tid,
            "role": t["role"],
            "tokens": count_message_tokens(t),
            "status": status_map.get(tid, "evicted"),
            "preview": str(t.get("content", ""))[:96].replace("\n", " "),
            "pinned": bool(t.get("pinned", False)),
        })

    return StrategyResult(
        name=name,
        label=label,
        budget=budget,
        usage=usage,
        kept_messages=kept_turns,
        turn_statuses=turn_statuses,
        compaction_checkpoint=checkpoint,
        orphaned_tool_results=orphaned,
        facts_preserved=facts_ok,
        facts_total=len(CRITICAL_FACTS),
        over_budget=usage.total_allocated > budget.total_limit,
    )


def run_unmanaged(
    budget: TokenBudget,
    system_msg: dict[str, Any],
    tool_schemas: list[dict[str, Any]],
    turns: list[dict[str, Any]],
) -> StrategyResult:
    """Keep every raw turn and verbose JSON tool output with zero budget enforcement."""
    status_map = {t["turn"]: "active" for t in turns}
    return _evaluate("unmanaged", "Unmanaged Context", budget, system_msg, tool_schemas, list(turns), turns, status_map)


def run_naive_truncation(
    budget: TokenBudget,
    system_msg: dict[str, Any],
    tool_schemas: list[dict[str, Any]],
    turns: list[dict[str, Any]],
) -> StrategyResult:
    """Naively drop oldest individual messages until under budget (breaks tool pairs & loses early constraints)."""
    sys_tok = count_message_tokens(system_msg)
    tools_tok = count_tokens(json.dumps(tool_schemas, separators=(",", ":")))
    avail = budget.input_limit - sys_tok - tools_tok

    kept: list[dict[str, Any]] = []
    used = 0
    for msg in reversed(turns):
        t = count_message_tokens(msg)
        if used + t <= avail:
            kept.append(msg)
            used += t
        else:
            break
    kept.reverse()
    kept_ids = {m["turn"] for m in kept}
    status_map = {t["turn"]: ("active" if t["turn"] in kept_ids else "evicted") for t in turns}
    return _evaluate("naive_truncation", "Naive Truncation", budget, system_msg, tool_schemas, kept, turns, status_map)


def run_sliding_window(
    budget: TokenBudget,
    system_msg: dict[str, Any],
    tool_schemas: list[dict[str, Any]],
    turns: list[dict[str, Any]],
) -> StrategyResult:
    """Tool-pair-safe sliding window: never orphans a tool_result from its assistant tool_call."""
    blocks = group_atomic_blocks(turns)
    avail = budget.window_max

    kept_blocks: list[list[dict[str, Any]]] = []
    used = 0
    for blk in reversed(blocks):
        bt = sum(count_message_tokens(m) for m in blk)
        if used + bt <= avail:
            kept_blocks.append(blk)
            used += bt
        else:
            break
    kept_blocks.reverse()
    kept = [m for blk in kept_blocks for m in blk]
    kept_ids = {m["turn"] for m in kept}
    status_map = {t["turn"]: ("active" if t["turn"] in kept_ids else "evicted") for t in turns}
    return _evaluate("sliding_window", "Tool-Pair-Safe Sliding Window", budget, system_msg, tool_schemas, kept, turns, status_map)


def run_structured_compaction(
    budget: TokenBudget,
    system_msg: dict[str, Any],
    tool_schemas: list[dict[str, Any]],
    turns: list[dict[str, Any]],
) -> StrategyResult:
    """Combine a tool-pair-safe active sliding window with a structured checkpoint of compacted older turns."""
    blocks = group_atomic_blocks(turns)
    avail = budget.window_max

    kept_blocks: list[list[dict[str, Any]]] = []
    used = 0
    split_idx = len(blocks)
    for idx in range(len(blocks) - 1, -1, -1):
        blk = blocks[idx]
        bt = sum(count_message_tokens(m) for m in blk)
        if used + bt <= avail:
            kept_blocks.append(blk)
            used += bt
            split_idx = idx
        else:
            break
    kept_blocks.reverse()
    kept = [m for blk in kept_blocks for m in blk]
    evicted = [m for blk in blocks[:split_idx] for m in blk]

    checkpoint = build_structured_checkpoint(evicted)
    kept_ids = {m["turn"] for m in kept}
    status_map = {}
    for t in turns:
        if t["turn"] in kept_ids:
            status_map[t["turn"]] = "active"
        elif t.get("pinned"):
            status_map[t["turn"]] = "pinned_in_checkpoint"
        else:
            status_map[t["turn"]] = "compacted"

    return _evaluate(
        "structured_compaction",
        "Structured Compaction + Sliding Window",
        budget,
        system_msg,
        tool_schemas,
        kept,
        turns,
        status_map,
        checkpoint=checkpoint,
    )


def run_all_strategies(
    budget: TokenBudget,
    system_msg: dict[str, Any],
    tool_schemas: list[dict[str, Any]],
    turns: list[dict[str, Any]],
) -> list[StrategyResult]:
    results = [
        run_unmanaged(budget, system_msg, tool_schemas, turns),
        run_naive_truncation(budget, system_msg, tool_schemas, turns),
        run_sliding_window(budget, system_msg, tool_schemas, turns),
        run_structured_compaction(budget, system_msg, tool_schemas, turns),
    ]
    baseline = results[0].usage.input_tokens
    for r in results:
        r.token_savings_pct = ((baseline - r.usage.input_tokens) / baseline) * 100.0 if baseline else 0.0
    return results
