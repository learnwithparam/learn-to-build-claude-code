# Build your own coding agent: twelve small agents, each one adds one idea.
MODULES := 01-agent-loop 02-bash-agent 03-tool-design 04-structured-planning \
	05-subagents-and-skills 06-context-compaction 07-task-system 08-background-tasks \
	09-agent-teams 10-team-protocols 11-autonomous-agents 12-worktree-isolation

.PHONY: help setup run test check verify clean $(MODULES)

help: ## Show the commands
	@grep -E '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  %-28s %s\n", $$1, $$2}'
	@echo "  make <module folder>        Run one module, for example: make 03-tool-design"

setup: ## Install the packages and make your .env settings file
	uv sync
	@test -f .env || (cp env.example .env && echo "Made .env. Paste your ANTHROPIC_API_KEY into it.")

run: 01-agent-loop ## Run the first module

$(MODULES):
	uv run python $@/agent.py

test: ## Run the offline tests. No key needed
	uv run python tests.py

check: ## Check the writing, the settings file and the model names
	uv run python scripts/check.py

verify: ## The paid proof: run every module on a real model
	uv run python scripts/verify.py

clean: ## Remove caches and the files the agents leave behind
	find . -type d -name "__pycache__" -prune -exec rm -rf {} +
	rm -rf .tasks .team .transcripts .worktrees
