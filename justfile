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

# Clone the private context repo into .context, or update it if it is there
context:
    #!/usr/bin/env bash
    set -euo pipefail
    # The clone is in the main checkout. A linked worktree gets a symlink to it.
    main_dir="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")"
    if [ -e "${main_dir}/.context/.git" ]; then
        git -C "${main_dir}/.context" pull --ff-only
    else
        git clone git@github.com:City-of-Helsinki/tilavarauspalvelu-context.git "${main_dir}/.context"
    fi
    if [ ! -e .context ] && [ ! -L .context ]; then
        ln -s "${main_dir}/.context" .context
    fi

# Create symlinks for Claude Code (AGENTS.md and skills)
claude-setup: claude-hooks
    @ln -sf AGENTS.md CLAUDE.md
    @mkdir -p .claude
    @ln -sf ../.agents/skills .claude/skills

# Claude Code reads .claude/settings.json only from the directory where the session starts.
# Create Claude Code hooks from .agents/hooks. Run again after claude-hooks.json changes.
claude-hooks: (_claude-hooks-in ".") (_claude-hooks-in "backend") (_claude-hooks-in "frontend")
    @ln -sfn ../.agents/hooks .claude/hooks

_claude-hooks-in dir:
    @mkdir -p {{ dir }}/.claude
    @[ -f {{ dir }}/.claude/settings.json ] || echo '{}' > {{ dir }}/.claude/settings.json
    @jq --slurpfile hooks .agents/hooks/claude-hooks.json '.hooks = $hooks[0]' {{ dir }}/.claude/settings.json > {{ dir }}/.claude/settings.json.tmp
    @mv {{ dir }}/.claude/settings.json.tmp {{ dir }}/.claude/settings.json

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
