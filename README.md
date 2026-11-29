# `flagsmith-django-migrator`

A spec-compliant Agent Skill ([agentskills.io](https://agentskills.io)) and deterministic Python AST toolkit that migrates legacy environment-variable and `settings.py`-based Django feature switches to **Flagsmith** using the official Go `flagsmith` CLI v2 and `flagsmith` Python SDK.

> **Status:** Under active phased development for Track 04 (Flagsmith Agent Skills) of the WeMakeDevs Flagsmith Hackathon.

## Repository Structure

- `SKILL.md` — Concise Agent Skill workflow (`< 250` lines) with progressive disclosure
- `references/` — Pattern specs, verified Go CLI v2 commands, Django SDK guide, and safety invariants
- `scripts/` — Deterministic Python stdlib AST scanner, validator, provisioner, migrator, and report generator
- `assets/` — Markdown report template
- `demo/legacy-django-app/` — Runnable Django + `pytest` verification target
- `tests/` — Unit and safety tests
