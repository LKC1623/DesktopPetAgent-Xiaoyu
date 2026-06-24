# Agent Phase 3 DeepSeek Structured Planner Plan

Goal: add optional natural-language planning for the dedicated Agent Console while keeping slash commands deterministic and offline.

Implemented boundary:

- Slash commands (`/calc`, `/time`, `/tools`, `/help`) stay on `CommandAgentPlanner` and do not create a DeepSeek client.
- Natural language is disabled by default through `AgentPlannerConfig`.
- When explicitly enabled with provider `deepseek`, `AgentPlannerRouter` routes natural-language requests to `DeepSeekAgentPlanner`.
- `DeepSeekAgentPlanner` sends only a minimal system instruction, the current Agent request, and safe READ_ONLY tool schemas.
- The planner never executes tools. It returns an `AgentPlan`; `ToolRegistry` and `AgentController` remain responsible for tool lookup, argument validation, risk checks, and execution.
- Planner work runs through `AgentPlannerTask` outside the Qt UI thread.
- Cancelled or stale planner results are ignored by `AgentUiController`.

Manual smoke:

```powershell
python -m scripts.smoke_deepseek_agent_planner --i-understand-this-sends-text-to-deepseek --request "帮我算 18 * (35 + 7)"
```

The smoke script may connect to DeepSeek and use quota. It does not execute tools, print API keys, print the full request, read chat history/profile/memory, or write files.
