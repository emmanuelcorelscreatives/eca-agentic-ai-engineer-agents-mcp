"""Unit tests for Lesson 17 Context Engineering & Token Budget Engine."""

from src.budget import TokenBudget, count_tokens
from src.context_rot_demo import build_debugging_session
from src.strategies import run_all_strategies


def test_five_zone_budget_sums_to_total():
    budget = TokenBudget(total_limit=4096)
    zones = budget.zone_limits()
    assert sum(zones.values()) == 4096
    assert zones["system"] == 614
    assert zones["tools"] == 614
    assert zones["summary"] == 819
    assert zones["window"] == 1433
    assert zones["output_headroom"] == 616


def test_unmanaged_overflows_budget():
    budget = TokenBudget(total_limit=4096)
    system_msg, tool_schemas, turns = build_debugging_session()
    results = run_all_strategies(budget, system_msg, tool_schemas, turns)
    unmanaged = results[0]
    assert unmanaged.over_budget is True
    assert unmanaged.usage.total_allocated > 4096


def test_naive_truncation_orphans_tool_result_or_loses_facts():
    budget = TokenBudget(total_limit=4096)
    system_msg, tool_schemas, turns = build_debugging_session()
    results = run_all_strategies(budget, system_msg, tool_schemas, turns)
    naive = results[1]
    assert naive.facts_preserved < naive.facts_total


def test_sliding_window_preserves_tool_pair_integrity():
    budget = TokenBudget(total_limit=4096)
    system_msg, tool_schemas, turns = build_debugging_session()
    results = run_all_strategies(budget, system_msg, tool_schemas, turns)
    sliding = results[2]
    assert sliding.over_budget is False
    assert sliding.orphaned_tool_results == 0


def test_structured_compaction_saves_60_percent_and_preserves_all_facts():
    budget = TokenBudget(total_limit=4096)
    system_msg, tool_schemas, turns = build_debugging_session()
    results = run_all_strategies(budget, system_msg, tool_schemas, turns)
    comp = results[3]
    assert comp.over_budget is False
    assert comp.orphaned_tool_results == 0
    assert comp.facts_preserved == comp.facts_total == 4
    assert comp.token_savings_pct >= 60.0
    assert comp.compaction_checkpoint is not None
    assert count_tokens("context engineering") > 0
