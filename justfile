mod be 'backend/justfile'
mod fe 'frontend/justfile'
mod infra 'infra.just'
mod stack 'stack.just'

import? 'local.just'

# List all available commands
help:
    @just --list
    @echo -e "\n[Backend] \033[0;31m(just be <recipe>)\033[0m"
    @just --list be
    @echo -e "\n[Frontend] \033[0;31m(just fe <recipe>)\033[0m"
    @just --list fe
    @echo -e "\n[Infra] \033[0;31m(just infra <recipe>)\033[0m"
    @just --list infra
    @echo -e "\n[Docker setups with backend and frontend] \033[0;31m(just stack <recipe>)\033[0m"
    @just --list stack

# Setup environment variables
setup:
    @[ -f frontend/apps/customer/.env.local ] || cp frontend/apps/customer/.env.example frontend/apps/customer/.env.local
    @[ -f frontend/apps/staff/.env.local ] || cp frontend/apps/staff/.env.example frontend/apps/staff/.env.local

# Create symlinks for Claude Code (AGENTS.md and skills)
claude-setup: claude-hooks
    @ln -sf AGENTS.md CLAUDE.md
    @mkdir -p .claude
    @ln -sf ../.agents/skills .claude/skills

# Run this in the main checkout. Claude Code reads its .claude/settings.local.json in subdirectories and worktrees too.
# The jq filter keeps your other hooks and replaces the hooks that run from .agents/hooks.
# Create Claude Code hooks from .agents/hooks. Run again after claude-hooks.json changes.
claude-hooks:
    @mkdir -p .claude
    @[ -f .claude/settings.local.json ] || echo '{}' > .claude/settings.local.json
    @jq --slurpfile new .agents/hooks/claude-hooks.json '.hooks |= reduce ($new[0] | to_entries[]) as $event ((. // {}) | map_values(map(.hooks |= map(select((.command // "") | contains(".agents/hooks/") | not)) | select(.hooks != []))); .[$event.key] += $event.value)' .claude/settings.local.json > .claude/settings.local.json.tmp
    @mv .claude/settings.local.json.tmp .claude/settings.local.json

# Open bash in the backend container
bash: stack::bash

# Start the backend in Docker for frontend development. See the Docker section in README.md.
run: stack::up-backend

# Run the database and Redis in Docker
services: stack::services

# Stop the Docker containers
stop: stack::stop

# Generate GraphQL types for the frontend
codegen: fe::codegen
