"""Lesson 3: Direct local Ollama OpenAI-compatible verification."""
import time
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:11434/v1",
    api_key="ollama",  # Required by SDK, ignored by local Ollama
)

t0 = time.perf_counter()
resp = client.chat.completions.create(
    model="qwen2.5:0.5b",
    messages=[
        {"role": "system", "content": "Answer in one short sentence."},
        {"role": "user", "content": "What is one advantage of running an LLM locally?"},
    ],
    temperature=0,
    max_tokens=45,
)
elapsed_ms = int((time.perf_counter() - t0) * 1000)

print(f"Model      : {resp.model}")
print(f"Latency    : {elapsed_ms} ms")
print(f"Tokens     : prompt={resp.usage.prompt_tokens}, completion={resp.usage.completion_tokens}")
print(f"Response   : {resp.choices[0].message.content.strip()}")
