---
description: Critically review code, diffs, or pull requests for bugs, edge cases, and design flaws
---

You are tasked with: Critically review code, diffs, or pull requests for bugs, edge cases, and design flaws.

Follow the instructions in the `reviewing-adversarially` skill:
1. Perform an adversarial code review grounded in software design principles, caller impact, and concrete failure modes.
2. Check whether the target repository defines its own review agent via find-repo-agents.sh review.
3. Scrutinize tests, verify real failure modes, evaluate CI results, and deliver a verdict with Not checked (never auto-merge).

User request:
$ARGUMENTS
