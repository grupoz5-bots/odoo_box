---
#name: clickup
description: Manage ClickUp project tasks - view status, update phases, create tasks, sync commits, and track time using the global clickup-cli.
allowed-tools: Bash(clickup:*), Bash(npx:*), Bash(tsx:*)
model: sonnet
---

## Context
You have access to the global `clickup` CLI tool (installed from `/home/gor/Documents/devs/clickup-cli`). This is a reusable npm package that works across any repository and provides task management, time tracking, project management, and git sync capabilities.

## Configuration

### Project Setup (.clickuprc)
Each repository has a `.clickuprc` file in the root with project-specific configuration:
```json
{
  "workspace": "Software-Development",
  "listId": "901322155956",
  "teamId": "123456",
  "taskMapping": {
    "phase1": "86ad31dpz",
    "phase2": "86ad31du2",
    "phase3": "86ad31dyp",
    "phase4": "86ad31e6a"
  }
}
```

### API Key (.env)
The `CLICKUP_API_KEY` is loaded automatically from the repository's `.env` file:
```bash
CLICKUP_API_KEY=pk_162113868_4SH2LZA2ZYF0FHF3TPOYH58VATW83TWB
```

**Configuration Hierarchy** (priority order):
1. CLI flags (e.g., `--api-key`)
2. Process environment variables
3. Project `.env` file (CLICKUP_API_KEY)
4. Project `.clickuprc`
5. Global config (`~/.clickuprc`)

## Available Commands

### 1. Project Management (`clickup project`)
**Purpose**: Manage project phases and track overall progress

**Capabilities**:
- View all phase statuses with completion indicators
- Update phase progress and status
- Track phase-level work items
- Add comments to phases

**Quick Commands**:
```bash
# View project status (all phases)
clickup project status

# Update a specific phase
clickup project update <phase-name>

# View specific phase details
clickup project view <phase-name>
```

**Example Output**:
```
Project Status

✅ Closed phase1
  https://app.clickup.com/t/86ad31dpz

🔄 in progress phase2
  https://app.clickup.com/t/86ad31du2

⏳ Open phase3
  https://app.clickup.com/t/86ad31dyp
```

### 2. Task Management (`clickup task`)
**Purpose**: Create, view, and manage individual ClickUp tasks

**Capabilities**:
- List tasks in current workspace/list
- Create new tasks with descriptions
- Update task statuses
- Add comments to tasks
- View detailed task information

**Quick Commands**:
```bash
# List all tasks
clickup task list

# View specific task
clickup task view <task-id>

# Create new task
clickup task create "Task title" --description "Task description"

# Update task status
clickup task update <task-id> --status "in progress"

# Add comment to task
clickup task comment <task-id> "Your comment here"
```

### 3. Time Tracking (`clickup time`)
**Purpose**: Log time entries to ClickUp tasks

**Capabilities**:
- Log time with duration and description
- Automatic interval calculation (prevents overlaps)
- Support for backdating entries
- Billable/non-billable tracking

**Quick Commands**:
```bash
# Log 2 hours to a task (ending now)
clickup time log <task-id> --hours 2 --description "Work description"

# Log time for a specific date
clickup time log <task-id> --hours 5 --date "2025-01-10" --description "Backend work"

# View time entries for a task
clickup time list <task-id>
```

**Example from Script**:
The CLI automatically calculates start/end intervals to prevent overlapping time entries that ClickUp API rejects.

### 4. Git Commit Sync (`clickup sync`)
**Purpose**: Sync git commits to ClickUp tasks automatically

**How it works**:
- Scans recent git commit messages for task references
- Supports formats: `#TASK-abc123`, `CU-abc123`, `clickup-abc123`
- Adds commit info as comments to referenced tasks
- Links code changes to project tasks

**Quick Commands**:
```bash
# Sync last 10 commits (default)
clickup sync

# Sync last 20 commits
clickup sync --limit 20

# Sync commits from specific branch
clickup sync --branch main
```

**Tip**: Reference ClickUp tasks in commit messages:
```
feat(auth): add login rate limiting #TASK-abc123

This commit will be automatically linked to task TASK-abc123
```

### 5. Initialize Project (`clickup init`)
**Purpose**: Set up ClickUp CLI for a new repository

**Capabilities**:
- Interactive configuration wizard
- Choose between global API key or per-project `.env`
- Discover workspaces, spaces, and lists
- Create `.clickuprc` configuration file

**Usage**:
```bash
# Initialize in current repository
clickup init
```

## Your Task

When the user invokes `/clickup`, help them with ClickUp project management by:

1. **Understanding Intent**: Determine what they want to do:
   - View project status (phases)?
   - Update a phase or task?
   - Log time to tasks?
   - Sync recent commits?
   - Create new tasks?
   - View task details?

2. **Verify Setup**: Check that configuration is in place:
   - `.clickuprc` exists in repository root
   - `CLICKUP_API_KEY` is set in `.env` file
   - If missing, suggest running `clickup init`

3. **Execute Operation**: Run the appropriate `clickup` command:
   - Use `clickup project` for phase tracking and project status
   - Use `clickup task` for individual task operations
   - Use `clickup time` for logging work hours
   - Use `clickup sync` after commits with task references

4. **Interpret Results**:
   - Parse CLI output and present key information clearly
   - Show task IDs, URLs, and status changes
   - Highlight any errors or warnings
   - Suggest next steps when appropriate

5. **Best Practices**:
   - Log time as work is completed for accurate tracking
   - Add meaningful descriptions to time entries
   - Reference ClickUp task IDs in commit messages for auto-linking
   - Use `clickup project status` regularly to track overall progress
   - Keep phase updates current to reflect actual work state

## Example Workflows

### Workflow 1: Checking Project Status
```bash
# View all project phases
clickup project status

# View specific phase details
clickup project view phase2
```

### Workflow 2: Logging Time After Work Session
```bash
# Log time to Phase 2 task
clickup time log 86ad31du2 --hours 3 --description "Implemented RAG infrastructure"

# Log time for yesterday
clickup time log 86ad31du2 --hours 4 --date "2025-01-09" --description "Vector store setup"
```

### Workflow 3: Completing Work with Git Sync
```bash
# 1. Make commits with task references
git commit -m "feat(rag): add embeddings service #TASK-86ad31du2"

# 2. Sync commits to ClickUp (adds commit as comment)
clickup sync

# 3. View the updated task
clickup task view 86ad31du2
```

### Workflow 4: Setting Up New Repository
```bash
# Initialize ClickUp in a new repository
cd /path/to/new-repo
clickup init

# Follow the interactive prompts:
# - Choose workspace
# - Select list
# - Add taskMapping (optional for project phases)
# - Choose to use .env for API key
```

### Workflow 5: Task Management
```bash
# List all tasks in current project
clickup task list

# Create new task
clickup task create "Implement user authentication" --description "Add JWT-based auth"

# Update task status
clickup task update abc123 --status "in progress"

# Add comment
clickup task comment abc123 "Started implementation of JWT service"
```

## Important Notes

- **API Key**: Automatically loaded from `.env` file (no manual setup needed per command)
- **Task IDs**: Found in `.clickuprc` taskMapping or task URLs (e.g., `86ad31du2`)
- **Time Tracking**: CLI automatically prevents overlapping time entries
- **Configuration**: Each repository can have its own ClickUp workspace via `.clickuprc`
- **Reusability**: Same `clickup` command works in all repositories
- **Commit Format**: Use conventional commits: `type(scope): message #TASK-ID`

## Quick Reference Card

| Goal | Command |
|------|---------|
| Check project phases | `clickup project status` |
| View phase details | `clickup project view <phase-name>` |
| List tasks | `clickup task list` |
| Create task | `clickup task create "Title" --description "Desc"` |
| View task | `clickup task view <task-id>` |
| Log time | `clickup time log <task-id> --hours <N> --description "..."` |
| Sync commits | `clickup sync` |
| Initialize repo | `clickup init` |

## Legacy Scripts

Some legacy scripts still exist in `scripts/clickup/` for backward compatibility:
- `log-phase2-time.ts` - One-off script for bulk time logging to Phase 2
- Other older scripts may exist but are superseded by the global CLI

**Prefer using the global `clickup` CLI** for all new operations.

## Your Approach

1. **Ask First**: Understand what the user wants to accomplish
2. **Verify Config**: Check `.clickuprc` and `.env` exist (or run `clickup init`)
3. **Run Command**: Execute appropriate `clickup` command
4. **Parse Output**: Extract and present relevant info
5. **Suggest Next**: Recommend logical follow-up actions

Remember: Be proactive in suggesting the right `clickup` command for the task, but always confirm before making changes to ClickUp (especially status updates or task creation).
