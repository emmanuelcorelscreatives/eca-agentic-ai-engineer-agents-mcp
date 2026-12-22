"""Explicit 5-Zone Token Budget Allocator using real tiktoken counting."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
import json
import tiktoken


ENCODING_NAME = "cl100k_base"
_ENC = tiktoken.get_encoding(ENCODING_NAME)

# Illustrative frontier model input pricing ($3.00 per 1M input tokens)
COST_PER_1M_INPUT_TOKENS = 3.00


def count_tokens(text: str) -> int:
    """Count exact tokens using tiktoken cl100k_base."""
    if not text:
        return 0
    return len(_ENC.encode(text))


def count_message_tokens(msg: dict[str, Any]) -> int:
    """Count tokens for a single message including role & structural overhead."""
    tokens = 4  # message framing overhead
    tokens += count_tokens(str(msg.get("role", "")))
    tokens += count_tokens(str(msg.get("content", "")))
    if "tool_calls" in msg:
        tokens += count_tokens(json.dumps(msg["tool_calls"], separators=(",", ":")))
    if "tool_call_id" in msg:
        tokens += count_tokens(str(msg["tool_call_id"]))
    return tokens


@dataclass(frozen=True)
class TokenBudget:
    """Deterministic 5-zone token budget partition."""

    total_limit: int = 4096
    system_ratio: float = 0.15       # 15% System / Policy rules
    tools_ratio: float = 0.15        # 15% Tool schemas
    summary_ratio: float = 0.20      # 20% Rolling summary / compacted memory
    window_ratio: float = 0.35       # 35% Active sliding window
    output_ratio: float = 0.15       # 15% Output generation headroom

    @property
    def system_max(self) -> int:
        return int(self.total_limit * self.system_ratio)

    @property
    def tools_max(self) -> int:
        return int(self.total_limit * self.tools_ratio)

    @property
    def summary_max(self) -> int:
        return int(self.total_limit * self.summary_ratio)

    @property
    def window_max(self) -> int:
        return int(self.total_limit * self.window_ratio)

    @property
    def output_headroom(self) -> int:
        return self.total_limit - (
            self.system_max + self.tools_max + self.summary_max + self.window_max
        )

    @property
    def input_limit(self) -> int:
        """Maximum tokens allowed for all input zones before generation."""
        return self.total_limit - self.output_headroom

    def zone_limits(self) -> dict[str, int]:
        return {
            "system": self.system_max,
            "tools": self.tools_max,
            "summary": self.summary_max,
            "window": self.window_max,
            "output_headroom": self.output_headroom,
        }


@dataclass
class ZoneUsage:
    system: int = 0
    tools: int = 0
    summary: int = 0
    window: int = 0
    output_headroom: int = 0
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def input_tokens(self) -> int:
        return self.system + self.tools + self.summary + self.window

    @property
    def total_allocated(self) -> int:
        return self.input_tokens + self.output_headroom

    def estimated_cost_usd(self, calls: int = 1000) -> float:
        """Estimated input cost across N agent calls."""
        return round((self.input_tokens * calls / 1_000_000) * COST_PER_1M_INPUT_TOKENS, 4)

    def to_dict(self) -> dict[str, Any]:
        return {
            "system": self.system,
            "tools": self.tools,
            "summary": self.summary,
            "window": self.window,
            "output_headroom": self.output_headroom,
            "input_tokens": self.input_tokens,
            "total_allocated": self.total_allocated,
            "cost_per_1k_calls_usd": self.estimated_cost_usd(1000),
        }
