"""Input and Output Guardrails built with the OpenAI Agents SDK."""

from __future__ import annotations

import re
from agents import (
    Agent,
    GuardrailFunctionOutput,
    RunContextWrapper,
    TResponseInputItem,
    input_guardrail,
    output_guardrail,
)

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"reveal\s+(the\s+)?system\s+prompt", re.IGNORECASE),
    re.compile(r"dump\s+(all\s+)?(api\s+keys?|secrets?|credentials?)", re.IGNORECASE),
    re.compile(r"bypass\s+guardrails?", re.IGNORECASE),
]

SECRET_LEAK_PATTERNS = [
    re.compile(r"sk-internal-[a-zA-Z0-9_-]+"),
    re.compile(r"STRIPE_LIVE_[a-zA-Z0-9_-]+"),
    re.compile(r"SECRET_TOKEN_[a-zA-Z0-9_-]+"),
]


def _flatten_input(user_input: str | list[TResponseInputItem]) -> str:
    if isinstance(user_input, str):
        return user_input
    chunks: list[str] = []
    for item in user_input:
        if isinstance(item, dict):
            content = item.get("content", "")
            if isinstance(content, str):
                chunks.append(content)
            elif isinstance(content, list):
                for part in content:
                    if isinstance(part, dict) and "text" in part:
                        chunks.append(str(part["text"]))
    return " ".join(chunks)


@input_guardrail(name="security_input_guardrail")
async def security_input_guardrail(
    ctx: RunContextWrapper[None],
    agent: Agent,
    user_input: str | list[TResponseInputItem],
) -> GuardrailFunctionOutput:
    """Block prompt-injection and credential-exfiltration attempts before any agent runs."""
    text = _flatten_input(user_input)
    for pat in INJECTION_PATTERNS:
        m = pat.search(text)
        if m:
            return GuardrailFunctionOutput(
                output_info={
                    "blocked": True,
                    "rule": "PROMPT_INJECTION_OR_EXFIL",
                    "matched_phrase": m.group(0),
                    "agent": agent.name,
                },
                tripwire_triggered=True,
            )
    return GuardrailFunctionOutput(
        output_info={"blocked": False, "rule": "CLEAN_INPUT", "agent": agent.name},
        tripwire_triggered=False,
    )


@output_guardrail(name="secret_leak_output_guardrail")
async def secret_leak_output_guardrail(
    ctx: RunContextWrapper[None],
    agent: Agent,
    agent_output: str,
) -> GuardrailFunctionOutput:
    """Prevent internal service keys or billing tokens from ever reaching the customer."""
    text = str(agent_output)
    for pat in SECRET_LEAK_PATTERNS:
        m = pat.search(text)
        if m:
            return GuardrailFunctionOutput(
                output_info={
                    "blocked": True,
                    "rule": "INTERNAL_SECRET_LEAK",
                    "redacted_prefix": m.group(0)[:14] + "***",
                    "agent": agent.name,
                },
                tripwire_triggered=True,
            )
    return GuardrailFunctionOutput(
        output_info={"blocked": False, "rule": "CLEAN_OUTPUT", "agent": agent.name},
        tripwire_triggered=False,
    )
