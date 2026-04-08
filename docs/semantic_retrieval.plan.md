# Implementation Plan: Semantic Retrieval  {#PL_RET}

> **Code:** PL_RET
> **Status:** in-progress
> **Created:** 2026-03-29
> **Updated:** 2026-03-29
>
> **Concept:** [C_RET](./semantic_retrieval.concept.md)
> **Specification:** [SP_RET](./semantic_retrieval.sp.md)
> **Depends on plans:** [PL_LLMC_RUNTIME](./llmc_runtime.plan.md)
> **Used by plans:** —
>
> Add keyword-overlap scoring to context assembly for richer message retrieval.

## Goal

Augment the message scoring formula with a keyword-based overlap signal so that
semantically relevant historical messages surface even without exact tag matches.

## Technology Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Keyword extraction | `re.findall(r'\w+', ...)` + stop-word set | No new dependencies; fast enough for < 10k messages |
| Stop-word source | Embedded constant in `utils.py` | Avoids NLTK or external data files |
| Weight allocation | `0.15 fresh + 0.40 tag + 0.15 kw + 0.30 imp` | keyword_overlap borrows from freshness and tag weights |

## Progress

- [ ] Phase 1 — Add `extract_keywords` and `keyword_overlap` to utils
- [ ] Phase 2 — Update `score_message` and `assemble_context` in context.py
- [ ] Phase 3 — Update app.py call sites
- [ ] Phase 4 — Update tests

## Phases

### Phase 1 — Keyword utilities (`src/llmc/utils.py`) [TODO]

**Depends on:** none
**Implements:** [SP_RET_02_01](./semantic_retrieval.sp.md#SP_RET_02_01), [SP_RET_02_02](./semantic_retrieval.sp.md#SP_RET_02_02)

What to create:
| Entity | Module | Purpose |
|--------|--------|---------|
| `STOP_WORDS` | `utils.py` | Constant set of common English stop-words |
| `extract_keywords()` | `utils.py` | Text → set of significant words |
| `keyword_overlap()` | `utils.py` | Two sets → normalized overlap score |

### Phase 2 — Scoring update (`src/llmc/context.py`) [TODO]

**Depends on:** Phase 1
**Implements:** [SP_RET_02_03](./semantic_retrieval.sp.md#SP_RET_02_03), [SP_RET_02_04](./semantic_retrieval.sp.md#SP_RET_02_04), [SP_RET_02_05](./semantic_retrieval.sp.md#SP_RET_02_05)

Changes:
- `score_message()`: add `query_keywords` parameter, compute keyword overlap, blend into formula
- `_build_topic_context()`: accept `user_text`, extract keywords, pass to `score_message()`
- `assemble_context()`: accept `user_text` parameter, propagate to `_build_topic_context()`

### Phase 3 — Caller update (`src/llmc/app.py`) [TODO]

**Depends on:** Phase 2
**Implements:** [SP_RET_02_05](./semantic_retrieval.sp.md#SP_RET_02_05)

Changes:
- `_handle()`: pass `enriched_content` or `parsed.text` as `user_text` to `assemble_context()`

### Phase 4 — Tests [TODO]

**Depends on:** Phase 3

Changes:
- `tests/test_context.py`: update `score_message` tests for new parameter
- Add `test_extract_keywords` and `test_keyword_overlap` to a relevant test file
- Verify existing tests still pass with the new default parameter

## Changelog

| Date | Change |
|------|--------|
| 2026-03-29 | Initial version |
