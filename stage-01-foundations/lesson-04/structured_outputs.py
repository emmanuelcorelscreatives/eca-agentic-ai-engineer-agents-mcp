"""Lesson 4 Lab 3: Pydantic v2 JSON Schema Enforcement & ValidationError Guard."""

import json
import os
import time
from typing import Literal
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, ConfigDict, Field, ValidationError

load_dotenv()

MODEL = os.getenv("XAI_MODEL", "grok-4.20-0309-non-reasoning")
BASE_URL = os.getenv("XAI_BASE_URL", "https://api.x.ai/v1")


class AgentTriageResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    severity: Literal["low", "medium", "high", "critical"]
    category: Literal["payments", "database", "auth", "network", "other"]
    summary: str = Field(min_length=10, max_length=160)
    recommended_actions: list[str] = Field(min_length=1, max_length=3)
    confidence: float = Field(ge=0.0, le=1.0)


def main() -> None:
    api_key = os.getenv("XAI_API_KEY")
    if not api_key:
        raise RuntimeError("XAI_API_KEY is not set in the environment.")

    schema = AgentTriageResult.model_json_schema()
    print("=== 1. GENERATED PYDANTIC JSON SCHEMA ===")
    print(json.dumps(schema, indent=2))

    client = OpenAI(api_key=api_key, base_url=BASE_URL)
    incident = (
        "Checkout API started returning 502 errors after the 14:20 deploy. "
        "Customers in Lagos and London cannot complete card payments."
    )

    t0 = time.perf_counter()
    resp = client.chat.completions.create(
        model=MODEL,
        temperature=0,
        messages=[
            {
                "role": "system",
                "content": "You are an incident triage agent. Return only valid JSON matching the provided schema.",
            },
            {"role": "user", "content": incident},
        ],
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "agent_triage_result",
                "strict": True,
                "schema": schema,
            },
        },
    )
    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    raw_json = (resp.choices[0].message.content or "").strip()
    usage = resp.usage

    print("\n=== 2. LIVE SCHEMA-ENFORCED MODEL OUTPUT ===")
    print(
        f"Latency: {elapsed_ms} ms | prompt_tokens={usage.prompt_tokens} | "
        f"completion_tokens={usage.completion_tokens} | total_tokens={usage.total_tokens}"
    )
    print(raw_json)

    parsed = AgentTriageResult.model_validate_json(raw_json)
    print("\n=== 3. VALIDATED PYDANTIC OBJECT ===")
    print(f"  severity   = {parsed.severity!r}")
    print(f"  category   = {parsed.category!r}")
    print(f"  confidence = {parsed.confidence:.2f}")
    print(f"  summary    = {parsed.summary}")
    print(f"  actions    = {len(parsed.recommended_actions)} item(s)")
    for idx, act in enumerate(parsed.recommended_actions, 1):
        print(f"    {idx}. {act}")

    print("\n=== 4. DELIBERATE SCHEMA VIOLATION GUARD ===")
    bad_payload = json.dumps({
        "severity": "urgent",
        "category": "payments",
        "summary": "Too short",
        "recommended_actions": [],
        "confidence": 1.45,
        "hallucinated_key": True,
    })
    try:
        AgentTriageResult.model_validate_json(bad_payload)
    except ValidationError as exc:
        print(f"Caught ValidationError cleanly with {exc.error_count()} schema violation(s):")
        for err in exc.errors():
            loc = ".".join(str(x) for x in err["loc"])
            print(f"  - field={loc:<20} | type={err['type']:<22} | msg={err['msg']}")


if __name__ == "__main__":
    main()
