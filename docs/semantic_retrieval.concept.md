# Semantic Retrieval  {#C_RET}

> **Code:** C_RET
> **Status:** draft
> **Created:** 2026-03-29
> **Updated:** 2026-03-29
> **Author:** agent
>
> **Depends on:** [C_LLMC_01_01](./llmc_runtime.concept.md)
> **Used by:** —
> **Specification:** [SP_RET](./semantic_retrieval.sp.md)
> **Plan:** [semantic_retrieval.plan.md](./semantic_retrieval.plan.md)
>
> Enhance the topic context layer with keyword-based fuzzy matching across
> archived session messages and topic files, moving beyond the current
> exact-tag-only scoring.

## 1. Philosophy  {#C_RET_01}

### 1.1. Core Principle  {#C_RET_01_01}

The existing context engine selects topic-relevant messages exclusively through
tag membership and pre-scored tag values. This misses messages that are semantically
relevant but lack exact tag matches (e.g., a message about "deployment orchestration"
should surface when the user asks about "CI/CD pipeline").

Richer retrieval augments the existing scoring formula with a keyword-overlap
signal derived from the user's current message and candidate messages.

### 1.2. Design Constraints  {#C_RET_01_02}

- No external vector database or embedding service — the system must remain
  self-contained and start instantly.
- No new runtime dependencies — use only standard library capabilities.
- The existing scoring formula remains the foundation; the new signal is additive.
- Must not noticeably slow down context assembly for sessions with < 10 000 messages.

## 2. Domain Model  {#C_RET_02}

### 2.1. Key Entities  {#C_RET_02_01}

- **Keyword Set** — a normalized bag of significant words extracted from a message
  after stop-word removal and lowercasing.
- **Query Keywords** — the keyword set derived from the user's current input.
- **Candidate Keywords** — the keyword set for each historical message (can be
  computed lazily or cached in metadata).
- **Keyword Overlap Score** — a normalized count of shared keywords between
  query and candidate, divided by the size of the query keyword set.

### 2.2. Data Flows  {#C_RET_02_02}

```
user input
    ↓ extract keywords
query keywords  ─────────┐
                          ├──→ compute overlap ──→ keyword_score
candidate keywords ───────┘
                                     ↓
     existing score formula ────→ augmented score
```

## 3. Mechanisms  {#C_RET_03}

### 3.1. Core Algorithm  {#C_RET_03_01}

1. Extract keywords from the current user query (lowercase, strip punctuation,
   remove stop-words, keep tokens ≥ 3 characters).
2. For each candidate message in the session history:
   a. Extract keywords from `content` (or `summary` if `summary_only`).
   b. Compute `overlap = |query ∩ candidate| / |query|` (0.0 if query is empty).
3. Blend into the existing score: add `keyword_weight * overlap` to the formula.
4. The keyword weight is a configurable fraction (default ~0.15) redistributed
   from the existing tag_relevance weight.

### 3.2. Edge Cases  {#C_RET_03_02}

- Empty query → keyword_score = 0.0 → no impact on scoring.
- Very short messages (1–2 words) → keyword set may be empty → overlap = 0.0.
- Non-Latin scripts — keyword extraction works on Unicode word boundaries.

## 4. Integration Points  {#C_RET_04}

### 4.1. Dependencies  {#C_RET_04_01}

Extends [C_LLMC_02_01](./llmc_runtime.concept.md) (context assembly) and
[C_LLMC_01_02](./llmc_runtime.concept.md) (cheap persistence — no new storage).

### 4.2. API Surface  {#C_RET_04_02}

- Modified `score_message()` contract in the context engine.
- New utility function for keyword extraction in the utils module.

## Changelog

| Date | Change |
|------|--------|
| 2026-03-29 | Initial version |
