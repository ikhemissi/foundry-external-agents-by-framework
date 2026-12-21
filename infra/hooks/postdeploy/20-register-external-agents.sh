#!/usr/bin/env bash
# Registers the three agents in Foundry as external agents (infra/scripts/register_external_agents.py), with the
# deployer's identity (Foundry User on the project). Safe to run again.
set -euo pipefail
: "${FOUNDRY_PROJECT_ENDPOINT:?}"

uv run --quiet --no-project --python 3.12 --with azure-ai-projects==2.12.1 --with azure-identity==1.27.1 \
  python infra/scripts/register_external_agents.py
