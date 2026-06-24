# Safe Agent Core Design

## Background

The rebuilt voice line now has text chat, Live voice core, and Qt audio
boundaries separated. The Agent line starts from `6aae9d8 Add clean Qt live
audio adapters` and must remain independent from text chat, Gemini Live,
Qt audio runtime, and UI entry points.

This phase creates only a local, provider-neutral Agent core plus a small set of
read-only tools. It does not connect to a real LLM planner and does not expose a
user-facing Agent UI.

## Non-Goals

- Do not modify `app/controller.py`.
- Do not connect Agent to `ChatWindow`, `QuickChatWindow`, the desktop pet UI,
  hotkeys, Gemini Live, or Qt audio devices.
- Do not read `.env`, memory files, chat history, profile, or UI preferences.
- Do not execute shell, PowerShell, CMD, Python code, subprocesses, or dynamic
  imports from user input.
- Do not access the network.
- Do not implement file modification, OS automation, destructive actions, or
  external side effects.
- Do not add dependencies.

## Architecture

```text
Agent entry (future explicit UI or command)
-> AgentController
-> AgentPlanner
-> ToolRegistry
-> AgentTool
-> ToolResult
```

The Agent path is not a new chat source. It is an explicit business path with
its own request, plan, execution, confirmation, cancellation, and result models.

## Strict Boundaries

### Text Chat

- Main chat and quick chat remain text-only.
- `source="chat_window"` and `source="quick_chat"` only describe origin.
- Ordinary chat messages never trigger Agent.
- Agent does not call `_submit_text_message()` or `submit_user_message()`.

### Voice

- Agent does not import `app.voice`.
- Agent does not call `LiveConversationController`.
- Agent does not call `QtAudioCapture`, `QtAudioPlayback`, Gemini Live, or
  QtTextToSpeech.

### Runtime

- Agent core does not touch QWidget objects.
- Agent core emits Qt signals only from `AgentController`.
- Agent tools are explicitly registered; no directory scanning or config-driven
  class loading is allowed.

## States

```text
IDLE
PLANNING
AWAITING_CONFIRMATION
EXECUTING
COMPLETED
ERROR
CANCELLED
```

`AgentController` starts in `IDLE`. Errors and cancellation must return the
controller to a state where a later explicit request can run again.

## Tool Risk Model

```text
READ_ONLY
LOCAL_SIDE_EFFECT
EXTERNAL_SIDE_EFFECT
DESTRUCTIVE
```

Rules:

1. Only `READ_ONLY` tools may execute automatically.
2. `LOCAL_SIDE_EFFECT` and `EXTERNAL_SIDE_EFFECT` tools require confirmation for
   the exact pending `ToolCall`.
3. `DESTRUCTIVE` tools cannot be registered in this phase.
4. A planner cannot lower a tool risk. Registry metadata is authoritative.
5. Confirmation is single-use and tied to one `call_id`.

## Data Models

The core uses frozen data objects:

- `AgentRequest`
- `AgentPlan`
- `ToolCall`
- `ToolResult`
- `AgentRunResult`
- `AgentError`

`ToolCall` includes:

- `call_id`
- `tool_name`
- `arguments`
- `risk`
- `user_confirmation_required`

`ToolResult` includes:

- `call_id`
- `success`
- `safe_summary`
- `error_code`
- `duration_ms`

Results must not contain API keys, `.env` values, PCM contents, profile data,
memory data, raw sensitive file content, or full exception stacks.

## Tool Contract

Every tool declares:

- unique name;
- safe description;
- argument schema or validator;
- risk;
- timeout;
- `execute()`.

Before execution, the registry/controller validates:

1. tool is registered;
2. argument names are allowed;
3. argument values have expected types;
4. destructive tools are absent;
5. side-effect tools have confirmation;
6. active run is not cancelled;
7. call count budget is not exceeded.

## ToolRegistry

`ToolRegistry` is an allowlist. It:

- rejects duplicate normalized names;
- rejects unknown tools with `agent_tool_not_found`;
- normalizes case and surrounding whitespace;
- refuses `DESTRUCTIVE` tools;
- does not scan directories;
- does not dynamically load Python classes;
- lists only safe metadata: name, description, risk.

## AgentController

Responsibilities:

- accept explicit `AgentRequest`;
- call injected `AgentPlanner`;
- validate `AgentPlan`;
- execute at most three tool calls;
- stop on first tool failure;
- request confirmation before side-effect calls;
- support `confirm(call_id)`, `reject(call_id)`, and `cancel()`;
- ignore stale confirmations after a run finishes;
- allow only one active run at a time;
- emit safe state and result signals;
- avoid QWidget, chat, Gemini, voice, network, and shell concerns.

## Initial Tools

### CalculatorTool

Risk: `READ_ONLY`

Uses AST allowlisting for arithmetic:

- addition, subtraction, multiplication, division;
- parentheses;
- decimals;
- optional exponentiation with bounded exponent.

It rejects calls, attributes, imports, variable names, containers, excessive
length, unsupported operators, and division by zero.

### CurrentTimeTool

Risk: `READ_ONLY`

Uses an injected clock for tests. It returns local date/time fields and a safe
summary. It does not read location or use the network.

### ListCapabilitiesTool

Risk: `READ_ONLY`

Lists registered tools by name, description, and risk. It does not expose Python
class paths, object reprs, filesystem paths, or secrets.

## Future Extensions

### Independent Agent UI

Add a dedicated Agent panel or command surface. It sends `AgentRequest` only and
does not reuse ordinary chat message submission.

### Real LLM Planner

Add a planner behind an explicit provider boundary. The planner returns
structured `AgentPlan` objects and never executes tools directly.

### Windows Local Tools

Add each tool behind an allowlisted class with declared risk, exact argument
schema, confirmation behavior, and offline tests. Shell execution remains
forbidden unless a future design explicitly revisits it.

## Rollback Points

1. Revert documentation commit.
2. Revert core registry/controller commit.
3. Revert read-only tool commit.

Because Agent remains disconnected from app composition, each rollback is
isolated from chat, voice, and UI behavior.
