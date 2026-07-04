---
name: utils_skill
description: >
  Provides shared file and helper utilities used across all skills and agents.
  Centralizes common operations such as file I/O, formatting, and data validation.
---

# Utils Skill

## Goal
Expose reusable utility functions to avoid code duplication across skills and agents.

## Instructions
1. Import required helpers from `scripts/file_helpers.py`.
2. Use provided functions for file reading/writing, data normalization, and logging.
3. Do not add business logic here — keep utilities generic and side-effect free.

## Constraints
- All functions must be stateless and independently testable.
- Raise explicit exceptions with descriptive messages on failure.

## Examples
- Reading a JSON config: `load_json(path)` → `dict`
- Normalizing a supplier name: `normalize_text(name)` → `str`
