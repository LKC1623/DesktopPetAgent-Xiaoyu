# Agent Manual QA Checkpoint

Date: 2026-06-24

Scope: Agent Phase 9.5 end-to-end manual QA for the v1.6.2 Agent rebuild worktree.

This checkpoint does not add new tools or high-risk abilities. It verifies the existing Agent Console commands, text-chat isolation, local data behavior, and safety boundaries.

## Worktree Startup

Use only the Agent rebuild worktree:

```text
C:\Users\张航\Documents\Codex\2026-06-18\python-desktoppetagent-v162-agent
```

Recommended startup:

```powershell
cd C:\Users\张航\Documents\Codex\2026-06-18\python-desktoppetagent-v162-agent
python main.py
```

Before manual QA, confirm the worktree is clean:

```powershell
git status --short
```

## Optional .env Settings

The slash commands below are offline and do not require `.env`.

Natural language planning is optional. To test it manually, configure local values in `.env` or shell environment:

```text
AGENT_NATURAL_LANGUAGE_ENABLED=true
AGENT_PLANNER_PROVIDER=deepseek
DEEPSEEK_API_KEY=<local key>
```

Do not paste or display the real key in screenshots, logs, docs, issue comments, or commits.

## Open Agent Console

1. Start the desktop pet.
2. Press `Ctrl+Alt+A`.
3. Confirm the Agent Console opens.
4. Confirm Quick Chat does not open.
5. Press `Ctrl+Alt+Space`.
6. Confirm Quick Chat opens.
7. Confirm Agent Console is not triggered by `Ctrl+Alt+Space`.

## Slash Command Checklist

Run each command in Agent Console, one command at a time.

```text
/help
/tools
/calc 1+2*3
/time
/status
/today
```

Expected:

- `/help` lists commands on separate lines.
- `/tools` lists current safe capabilities.
- `/calc` returns the calculated result.
- `/time` returns local time.
- `/status` shows the workbench safety overview.
- `/today` shows today's tasks, reminders, overdue reminders, recent note summaries, and advice.
- None of these commands require confirmation.
- None of these commands contact DeepSeek.
- None of these commands write data.

## Notes QA

1. Submit:

   ```text
   /note add 数学复习：今天整理概率论第二章
   ```

2. Confirm the one-time confirmation prompt appears.
3. Click reject, then run `/notes`.
4. Confirm the rejected note was not saved.
5. Submit the same command again.
6. Click confirm once.
7. Run:

   ```text
   /notes
   ```

8. Copy the note ID shown in the result.
9. Run:

   ```text
   /note show <note_id>
   ```

Expected:

- Add requires one explicit confirmation.
- Reject does not save.
- Confirm saves exactly once.
- `/notes` lists summaries and IDs.
- `/note show` reads a single selected note.

## Tasks QA

1. Submit:

   ```text
   /task add high 完成桌宠 Agent Phase 9.5
   ```

2. Reject once and confirm the task is not listed by `/tasks`.
3. Submit again and confirm once.
4. Run:

   ```text
   /tasks
   ```

5. Copy the task ID.
6. Run:

   ```text
   /task show <task_id>
   ```

7. Run:

   ```text
   /task done <task_id>
   ```

8. Confirm once.
9. Run `/today`.

Expected:

- Task creation requires confirmation.
- Completion requires confirmation.
- Completed tasks are no longer shown as open tasks in `/today`.

## Reminders QA

1. Submit:

   ```text
   /remind 10m 站起来活动一下
   ```

2. Reject once and confirm it is not listed by `/reminders`.
3. Submit again and confirm once.
4. Run:

   ```text
   /reminders
   ```

5. Copy the reminder ID.
6. Run:

   ```text
   /remind cancel <reminder_id>
   ```

7. Confirm once.
8. Run `/today`.

Expected:

- Reminder creation requires confirmation.
- Reminder cancellation requires confirmation.
- Cancelled reminders are not shown as pending in `/today`.

## Chained Command Guard

Submit these accidental chained examples:

```text
/note add 明天复习 /notes
/task add 复习 /tasks
/remind 10m 休息 /reminders
```

Expected:

- The Agent shows a safe message that only one command can run at a time.
- It does not enter confirmation.
- It does not save the trailing slash command as note, task, or reminder content.

## /status QA

Run:

```text
/status
```

Expected:

- Shows current Agent abilities.
- Shows local note, task, and pending reminder counts.
- Shows recent note summaries only.
- Shows pending reminder summaries only.
- Shows natural language Planner status without exposing keys.
- Lists which features are offline.
- Lists which natural-language actions send the current request to DeepSeek.
- Lists which actions require one-time confirmation.
- Does not display full note content, task notes, storage paths, `.env`, API keys, memory, profile, or chat history.

## /today QA

Run:

```text
/today
```

Expected:

- Shows today's open tasks.
- Shows today's scheduled reminders.
- Shows overdue reminders.
- Shows the three most recent note titles or summaries.
- Shows a short suggestion.
- Does not display full note content, task notes, storage paths, `.env`, API keys, memory, profile, or chat history.
- Does not write any data.
- Does not contact DeepSeek.

## Natural Language Planner QA

Only run this section when `.env` or shell environment has explicitly enabled the DeepSeek planner.

Examples:

```text
帮我算一下 12*8+3
现在几点？
```

Expected:

- Read-only natural language requests may send the current request to DeepSeek.
- Slash commands still remain local and offline.
- Creating notes, tasks, or reminders from natural language must require one-time confirmation before saving.
- API keys are never displayed in the UI, logs, or error messages.

When natural language is disabled, the Agent should report that natural language planning is disabled and slash commands remain available.

## Text Chat Isolation QA

1. In the main chat window, send:

   ```text
   /task add 不应进入 Agent
   ```

2. In Quick Chat, send:

   ```text
   /note add 不应进入 Agent
   ```

Expected:

- Main Chat treats the text as ordinary chat text.
- Quick Chat treats the text as ordinary chat text.
- Neither opens Agent Console.
- Neither creates Agent notes, tasks, or reminders.
- `Ctrl+Alt+Space` remains Quick Chat only.
- `Ctrl+Alt+A` remains Agent Console only.

## Local Data Location

Agent local notes, tasks, and reminders are stored under the app-specific AppData location, not inside the repository worktree.

Expected:

- Tests use `tmp_path`.
- Manual app data uses the DesktopPetAgent AppData area.
- The repository must not gain `memory`, profile, chat history, `.env`, audio, or generated data changes from Agent command QA.

## Current Skipped Tests

The current Agent test suite has skipped cases for Windows symlink permission limits. This is expected on machines without symlink privileges and is not an Agent behavior failure.

## Next Phase Recommendations

- Keep adding Agent abilities in small phases with explicit risk levels.
- Prefer read-only commands first.
- Require one-time confirmation for local writes.
- Keep natural language planning separated from slash commands.
- Keep ordinary chat and Quick Chat isolated from Agent commands.

## Still Forbidden

- Do not add shell execution.
- Do not add arbitrary file access.
- Do not add browser control.
- Do not add network search.
- Do not add voice or Gemini integration through Agent Console.
- Do not write API keys into code, tests, docs, or commits.
- Do not push without explicit user approval.
