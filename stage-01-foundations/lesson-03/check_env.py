"""Lesson 3: Safe .env secret hygiene verification (never prints secrets)."""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(override=False)

def inspect_secret(var_name: str) -> str:
    val = os.getenv(var_name, "")
    if not val or val.startswith("replace_with"):
        return "MISSING"
    return f"LOADED (length={len(val)}, masked=****)"

if __name__ == "__main__":
    print("=== Agentic Lab Environment Audit ===")
    print(f".env.example present : {Path('.env.example').exists()}")
    print(f".gitignore present   : {Path('.gitignore').exists()}")
    print(f"LOCAL_API_BASE_URL   : {os.getenv('LOCAL_API_BASE_URL', 'http://localhost:11434/v1')}")
    print(f"LOCAL_MODEL          : {os.getenv('LOCAL_MODEL', 'qwen2.5:0.5b')}")
    print(f"CLOUD_API_BASE_URL   : {os.getenv('CLOUD_API_BASE_URL', 'https://api.x.ai/v1')}")
    print(f"CLOUD_MODEL          : {os.getenv('CLOUD_MODEL', 'grok-4.20-0309-non-reasoning')}")
    print(f"XAI_API_KEY status   : {inspect_secret('XAI_API_KEY')}")
