# Lesson 6: Building a Complete ReAct Agent in Pure Python (No Frameworks)

**Emmanuel Corels Academy — Agentic AI Engineer: The Complete AI Agents & MCP Course**

In this focused, crystal-clear hands-on lab, you build a complete multi-turn **ReAct** (**Reason → Act → Observe → Self-Correct**) AI agent in pure Python with zero hidden frameworks, and inspect every iteration visually in a live browser GUI.

## Files Included
- `pyproject.toml` — Clean `uv` project manifest (`openai`, `python-dotenv`).
- `react_agent.py` — Complete pure Python ReAct loop (`while step < MAX_STEPS:`) with 3 local e-commerce support tools (`search_orders_by_customer`, `get_order_details`, `calculate_refund`), structured JSON error recovery, and `react_trace.json` export.
- `react_dashboard_gui.py` — Interactive browser-based **ReAct Agent Loop Visualizer** served locally at `http://127.0.0.1:8766`.
- `commands.sh` — Exact commands demonstrated in Lesson 6.

## Quick Start
1. Set your API key:
   ```bash
   export XAI_API_KEY="your-xai-api-key-here"
   ```
2. Install dependencies:
   ```bash
   uv sync
   ```
3. Run the pure Python ReAct agent in your terminal:
   ```bash
   uv run python react_agent.py
   ```
4. Launch the interactive browser ReAct Loop Visualizer GUI:
   ```bash
   uv run python react_dashboard_gui.py
   # Open http://127.0.0.1:8766 in your browser
   ```

## Key Takeaways
- **Single-shot vs. ReAct loop:** One `while step < MAX_STEPS:` loop turns a single tool call into a multi-turn autonomous problem solver.
- **Self-correction without crashing:** Returning structured JSON errors with a recovery `hint` inside `role="tool"` lets the model observe the failure and fix its own next step.
- **Hard safety ceiling:** Always cap loops with `MAX_STEPS` (here `6`) so a confused agent can never spin forever or burn unlimited tokens.

Website: https://www.emmanuelcorels.com
