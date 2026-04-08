# Semantic Retrieval — Specification  {#SP_RET}

> **Code:** SP_RET
> **Status:** draft
> **Created:** 2026-03-29
> **Updated:** 2026-03-29
>
> **Concept:** [C_RET](./semantic_retrieval.concept.md)
> **Depends on specs:** [SP_LLMC_01_01](./llmc_runtime.sp.md)
> **Used by specs:** —
> **Plan:** [semantic_retrieval.plan.md](./semantic_retrieval.plan.md)
>
> Defines the keyword extraction utility, modified scoring formula,
> and updated context assembly contract.

## 01. Data Structures  {#SP_RET_01}

### 01_01. Stop-word Set  {#SP_RET_01_01}

A module-level constant in `utils.py` containing common English stop-words
(articles, prepositions, pronouns, common verbs). Approximately 80–120 words.

Invariants:
- All entries are lowercase strings.
- Set is immutable after module load.

## 02. Contracts  {#SP_RET_02}

### 02_01. extract_keywords  {#SP_RET_02_01}

Purpose: Extract a set of significant keywords from text.

Location: `src/llmc/utils.py`

Input:
| Parameter | Type | Required | Constraints |
|-----------|------|----------|-------------|
| text | str | yes | — |

Output:
| Field | Type | Description |
|-------|------|-------------|
| (return) | set[str] | Lowercase keywords, stop-words removed, length ≥ 3 |

Processing logic:
    FUNCTION extract_keywords(text):
        tokens = re.findall(r'\w+', text.lower())
        RETURN {t for t in tokens if len(t) >= 3 and t not in STOP_WORDS}

### 02_02. keyword_overlap  {#SP_RET_02_02}

Purpose: Compute overlap score between a query keyword set and a candidate keyword set.

Location: `src/llmc/utils.py`

Input:
| Parameter | Type | Required | Constraints |
|-----------|------|----------|-------------|
| query_kw | set[str] | yes | — |
| candidate_kw | set[str] | yes | — |

Output:
| Field | Type | Description |
|-------|------|-------------|
| (return) | float | `len(query & candidate) / len(query)` or 0.0 if query is empty |

### 02_03. Updated score_message  {#SP_RET_02_03}

Purpose: Augmented message scoring with keyword overlap.

Location: `src/llmc/context.py` — `ContextManager.score_message()`

Updated formula:
```
score = 0.15 * freshness + 0.40 * tag_relevance + 0.15 * keyword_overlap + 0.30 * importance + context_boost
```

New parameter:
| Parameter | Type | Required | Constraints |
|-----------|------|----------|-------------|
| query_keywords | set[str] | no | Default: empty set |

`importance` is sourced from `ContentScores`: uses detailed composite when
available (significance, practical_utility, etc.), falls back to `value` field.

When `query_keywords` is empty, `keyword_overlap` is 0.0 and the formula
reduces to the same relative weights as before (rescaled).

### 02_04. Updated _build_topic_context  {#SP_RET_02_04}

Purpose: Pass query keywords through to `score_message`.

Location: `src/llmc/context.py` — `ContextManager._build_topic_context()`

Change: Extract keywords from current user text and pass to `score_message()`.

### 02_05. Updated assemble_context  {#SP_RET_02_05}

Purpose: Accept and propagate user text for keyword extraction.

Location: `src/llmc/context.py` — `ContextManager.assemble_context()`

New parameter:
| Parameter | Type | Required | Constraints |
|-----------|------|----------|-------------|
| user_text | str | no | Default: "" |

## 03. Validation Rules  {#SP_RET_03}

### 03_01. Input Validation  {#SP_RET_03_01}

- `extract_keywords` returns empty set for empty/whitespace-only input.
- `keyword_overlap` returns 0.0 when query set is empty — never divides by zero.

## Changelog

| Date | Change |
|------|--------|
| 2026-03-29 | Initial version |
