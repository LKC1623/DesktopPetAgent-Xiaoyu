# Safe Agent Core Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a provider-neutral, safe Agent core with an allowlisted registry and read-only starter tools.

**Architecture:** Agent remains an independent path: explicit `AgentRequest` goes to `AgentController`, which asks an injected planner for an `AgentPlan`, validates tool calls through `ToolRegistry`, and executes only allowed tools. No existing chat, voice, UI, Gemini, shell, network, or memory path is connected.

**Tech Stack:** Python dataclasses, PySide6 signals for controller notifications, AST allowlisting for calculator parsing, pytest.

---

## File Map

- Create: `app/agent/__init__.py`
- Create: `app/agent/state.py`
- Create: `app/agent/models.py`
- Create: `app/agent/contracts.py`
- Create: `app/agent/registry.py`
- Create: `app/agent/controller.py`
- Create: `app/agent/fakes.py`
- Create: `app/agent/tools/__init__.py`
- Create: `app/agent/tools/calculator.py`
- Create: `app/agent/tools/clock.py`
- Create: `app/agent/tools/capabilities.py`
- Create: `tests/test_agent_registry.py`
- Create: `tests/test_agent_controller.py`
- Create: `tests/test_agent_tools.py`
- Create: `tests/test_agent_boundaries.py`

## Task 1: Document Safe Agent Architecture

**Files:**
- Create: `docs/superpowers/specs/2026-06-24-safe-agent-core-design.md`
- Create: `docs/superpowers/plans/2026-06-24-safe-agent-core-plan.md`

- [ ] **Step 1: Write the design document**

Describe Agent isolation from text chat, voice, UI, Gemini, memory, `.env`, and
shell execution.

- [ ] **Step 2: Verify docs**

Run:

```powershell
python -m pytest -q
git diff --check
```

- [ ] **Step 3: Commit docs only**

Run:

```powershell
git add -- docs/superpowers/specs/2026-06-24-safe-agent-core-design.md docs/superpowers/plans/2026-06-24-safe-agent-core-plan.md
git commit -m "Document safe agent architecture"
```

## Task 2: Agent Registry And Controller Core

**Files:**
- Create: `app/agent/state.py`
- Create: `app/agent/models.py`
- Create: `app/agent/contracts.py`
- Create: `app/agent/registry.py`
- Create: `app/agent/controller.py`
- Create: `app/agent/fakes.py`
- Create: `app/agent/__init__.py`
- Create: `tests/test_agent_registry.py`
- Create: `tests/test_agent_controller.py`
- Create: `tests/test_agent_boundaries.py`

- [ ] **Step 1: Write failing registry tests**

Cover allowlisted registration, duplicate name rejection, unknown tool errors,
name normalization, absence of directory scanning, and destructive tool refusal.

- [ ] **Step 2: Write failing controller tests**

Cover `IDLE`, `PLANNING`, read-only execution, side-effect confirmation,
reject, confirm exact call, cancel, call budget, unknown tools, invalid args,
tool errors, active run blocking, and no chat/voice side effects.

- [ ] **Step 3: Run RED tests**

Run:

```powershell
python -m pytest tests/test_agent_registry.py tests/test_agent_controller.py tests/test_agent_boundaries.py -q
```

Expected: fail because `app.agent` does not exist.

- [ ] **Step 4: Implement core models and contracts**

Create frozen `AgentRequest`, `AgentPlan`, `ToolCall`, `ToolResult`,
`AgentRunResult`, and `AgentError`. Add `AgentState` and `ToolRisk`.

- [ ] **Step 5: Implement registry and controller**

Keep implementation provider-neutral. Do not import `app.voice`,
`app.controller`, QtMultimedia, Gemini, subprocess, shell, or network modules.

- [ ] **Step 6: Verify and commit core**

Run:

```powershell
python -m pytest tests/test_agent_registry.py tests/test_agent_controller.py tests/test_agent_boundaries.py -q
python -m pytest tests/test_text_chat_contract.py tests/test_voice_core.py tests/test_qt_audio_capture.py tests/test_qt_audio_playback.py -q
python -m pytest -q
git diff --check
```

Commit:

```powershell
git add -- app/agent/__init__.py app/agent/state.py app/agent/models.py app/agent/contracts.py app/agent/registry.py app/agent/controller.py app/agent/fakes.py tests/test_agent_registry.py tests/test_agent_controller.py tests/test_agent_boundaries.py
git commit -m "Add provider-neutral safe agent core"
```

## Task 3: Read-Only Starter Tools

**Files:**
- Create: `app/agent/tools/__init__.py`
- Create: `app/agent/tools/calculator.py`
- Create: `app/agent/tools/clock.py`
- Create: `app/agent/tools/capabilities.py`
- Create: `tests/test_agent_tools.py`
- Modify only if needed: `tests/test_agent_boundaries.py`

- [ ] **Step 1: Write failing tool tests**

Cover calculator arithmetic, code execution rejection, function/attribute
rejection, expression length rejection, division-by-zero handling, injected
clock behavior, and safe capability metadata.

- [ ] **Step 2: Run RED tests**

Run:

```powershell
python -m pytest tests/test_agent_tools.py -q
```

Expected: fail because starter tools do not exist.

- [ ] **Step 3: Implement tools**

Use AST allowlisting for calculator. Use injected clock for current time. Use
registry metadata for capabilities.

- [ ] **Step 4: Verify and commit tools**

Run:

```powershell
python -m pytest tests/test_agent_registry.py tests/test_agent_controller.py tests/test_agent_tools.py tests/test_agent_boundaries.py -q
python -m pytest tests/test_text_chat_contract.py tests/test_voice_core.py tests/test_qt_audio_capture.py tests/test_qt_audio_playback.py -q
python -m pytest -q
git diff --check
```

Commit:

```powershell
git add -- app/agent/tools/__init__.py app/agent/tools/calculator.py app/agent/tools/clock.py app/agent/tools/capabilities.py tests/test_agent_tools.py tests/test_agent_boundaries.py
git commit -m "Add read-only starter agent tools"
```

## Safety Checks Before Every Commit

Run:

```powershell
git status --short -- .env memory/chat_history.json memory/profile.json memory/ui_preferences.json assets/character/idle.png assets/character/pet requirements-skills.txt trae_skills
Get-ChildItem -Recurse -Include *.wav,*.mp3,*.pcm,*.ogg,*.m4a,*.flac -File
rg -n "eval\\(|exec\\(|os\\.system|subprocess|powershell|cmd\\.exe|shell=True" app/agent tests/test_agent_*.py
```

Expected:

- protected files untouched;
- no generated audio files;
- runtime Agent code has no dangerous execution calls;
- test-only dangerous strings appear only in rejection tests.
