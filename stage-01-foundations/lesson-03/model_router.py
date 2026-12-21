"""Lesson 3: Unified Local + Cloud OpenAI-Compatible Model Router."""
import os
import time
from typing import Literal
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel

load_dotenv(override=False)

class BackendConfig(BaseModel):
    name: Literal["local", "cloud"]
    base_url: str
    model: str
    api_key_env: str | None = None

BACKENDS: dict[str, BackendConfig] = {
    "local": BackendConfig(
        name="local",
        base_url=os.getenv("LOCAL_API_BASE_URL", "http://localhost:11434/v1"),
        model=os.getenv("LOCAL_MODEL", "qwen2.5:0.5b"),
        api_key_env=None,
    ),
    "cloud": BackendConfig(
        name="cloud",
        base_url=os.getenv("CLOUD_API_BASE_URL", "https://api.x.ai/v1"),
        model=os.getenv("CLOUD_MODEL", "grok-4.20-0309-non-reasoning"),
        api_key_env="XAI_API_KEY",
    ),
}

def get_client(backend_name: Literal["local", "cloud"]) -> tuple[OpenAI, BackendConfig]:
    cfg = BACKENDS[backend_name]
    api_key = os.getenv(cfg.api_key_env, "") if cfg.api_key_env else "ollama"
    if not api_key:
        raise RuntimeError(f"Missing required environment variable: {cfg.api_key_env}")
    return OpenAI(base_url=cfg.base_url, api_key=api_key), cfg

def ask_model(backend_name: Literal["local", "cloud"], prompt: str) -> dict:
    client, cfg = get_client(backend_name)
    t0 = time.perf_counter()
    resp = client.chat.completions.create(
        model=cfg.model,
        messages=[
            {"role": "system", "content": "Reply in one concise technical sentence."},
            {"role": "user", "content": prompt},
        ],
        temperature=0,
        max_tokens=60,
    )
    elapsed_ms = int((time.perf_counter() - t0) * 1000)
    return {
        "backend": cfg.name,
        "base_url": cfg.base_url,
        "model": resp.model,
        "latency_ms": elapsed_ms,
        "total_tokens": resp.usage.total_tokens if resp.usage else 0,
        "reply": resp.choices[0].message.content.strip(),
    }

if __name__ == "__main__":
    question = "Why should AI agents support both local and cloud model backends?"
    print(f"Prompt: {question}\n")
    for target in ("local", "cloud"):
        result = ask_model(target, question)
        print(f"[{result['backend'].upper()}] {result['model']} @ {result['base_url']}")
        print(f"  Latency : {result['latency_ms']} ms | Total tokens: {result['total_tokens']}")
        print(f"  Reply   : {result['reply']}\n")
