import sys
import httpx
import pydantic
from pydantic import BaseModel, Field


class AgentToolSchema(BaseModel):
    name: str = Field(..., description="Unique MCP tool identifier")
    version: str = Field(..., description="Semantic version")
    safe_readonly: bool = True


def main() -> None:
    tool = AgentToolSchema(name="search_orders", version="1.0.0", safe_readonly=True)
    print(f"Python Runtime : {sys.version.split()[0]}")
    print(f"httpx Version  : {httpx.__version__}")
    print(f"pydantic Ver   : {pydantic.__version__}")
    print(f"Validated Tool : {tool.model_dump_json()}")
    print("STATUS         : Python Agentic Lab READY")


if __name__ == "__main__":
    main()
