# ADR-0004: Structure-aware chunking for legal and policy text

- **Status:** Accepted
- **Date:** 2026-10-29

## Context
Regulations and policies have natural units: chapter, article, paragraph, point. Citations must point to these units.

## Problem
How to split documents so that chunks keep requirements intact and give exact citations.

## Options considered
1. Fixed-size chunks.
2. Recursive character/token splitting.
3. Structure-aware: split on article/paragraph/section boundaries, with a size cap and small overlap.
4. Semantic chunking (split where embedding similarity drops).

## Decision
Option 3 as default; option 2 as the measured baseline; option 4 only as an optional experiment.

## Reasons
- A chunk equal to "Article 33(1)" gives an exact, verifiable citation (G6).
- Each chunk stores its heading path, e.g. `GDPR > Chapter IV > Section 2 > Article 33 > 1`, so small chunks keep context for retrieval and display.
- Splitting mid-requirement is a common cause of wrong answers on legal text.

## Trade-offs
- Parser must recognise structure in PDF/DOCX/HTML; harder than fixed-size.
- Unit sizes vary; very long articles need the size cap.

## Evidence plan
Measured: structure-aware vs recursive on the development set. No chunk size is claimed as optimal.

## Revisit when
Experiments show another method gives better end-to-end results.
