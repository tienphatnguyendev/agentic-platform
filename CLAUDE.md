# agentic-platform

## Superpowers

This project uses [Superpowers](https://github.com/obra/superpowers) — a skills library for Claude Code that enforces TDD, structured debugging, collaborative design, and subagent-driven development.

Skills are in `.claude/skills/`. A SessionStart hook auto-injects the bootstrap so Claude checks for relevant skills before every response.

### Available Skills

- **brainstorming** — design before code; required before any implementation
- **writing-plans** — detailed implementation plans with exact file paths
- **subagent-driven-development** — parallel subagent execution with two-stage review
- **executing-plans** — batch plan execution with human checkpoints
- **test-driven-development** — RED-GREEN-REFACTOR cycle; enforced
- **systematic-debugging** — 4-phase root cause process
- **verification-before-completion** — verify fixes actually work
- **requesting-code-review** — pre-review checklist
- **receiving-code-review** — responding to feedback
- **using-git-worktrees** — isolated parallel development branches
- **finishing-a-development-branch** — merge/PR decision workflow
- **dispatching-parallel-agents** — concurrent subagent workflows
- **writing-skills** — create new skills following best practices
