# ADR-0006: Own orchestration code for the application harness

- **Status:** Accepted
- **Date:** 2026-10-29

## Context
The query path has 11 steps. Most are security or selection decisions that must be deterministic and testable.

## Problem
Whether to build the pipeline on an orchestration framework or in plain code.

## Options considered
1. LangChain.
2. LlamaIndex.
3. Haystack.
4. Plain Python modules with typed interfaces.

## Decision
Option 4 for the core. Frameworks may appear only in isolated tooling (e.g. Ragas in the evaluation extra, ADR-0012).

## Reasons
- Each step (guards, filters, fusion, context, validation) is a small function with its own tests.
- Framework abstractions hide exactly the parts that matter for security and for explaining the design.
- Fewer fast-changing dependencies in the core. Dependency check: Ragas alone pulls in seven LangChain packages, including an OpenAI adapter, which is why it stays out of the core.

## Trade-offs
More code to write and maintain; no ready-made integrations.

## Revisit when
A framework would remove large amounts of code without hiding the security path.
