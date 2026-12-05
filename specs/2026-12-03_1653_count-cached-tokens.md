# Count cached tokens and stop double-counting history

Idea `context_visualizer-1203-1`, approved 2026-12-03.

## Problem

The Claude tab's "Conversation history" slice comes from
`_read_conversation_history()` in `backend/parsers/claude_parser.py`. It takes
`usage.input_tokens` from the last assistant turn in the newest session
`.jsonl` and adds it to the bar as one more slice. Two things are wrong.

1. **Cached tokens are ignored.** Claude Code uses prompt caching, so almost
   all of a request's prompt is reported in `cache_read_input_tokens` and
   `cache_creation_input_tokens`, and `input_tokens` is only the uncached tail.
   A real assistant line from a current Claude Code session reads
   `input_tokens: 2, cache_creation_input_tokens: 142388,
   cache_read_input_tokens: 86669`. The app shows that conversation as
   2 tokens of history.
2. **History is double-counted.** The usage on that line is the size of the
   whole prompt Claude Code sent: system prompt, tools, CLAUDE.md files,
   skills, rules, memory and the conversation. Those files already have their
   own slices, so adding the full figure again counts them twice. (Today the
   first bug hides the second, because the figure is tiny.)

## Spec

### Measuring the last turn

- Read the newest `.jsonl` tail as today (`seek(-8192, 2)`, never the whole file).
- Walk lines from the end. Take the first assistant line (`type` or `role` is
  `assistant`) that:
  - is not a subagent turn (`isSidechain` is not true), and
  - has usage whose prompt total is above 0 (skips synthetic lines).
- Its **measured context** is
  `input_tokens + cache_creation_input_tokens + cache_read_input_tokens`,
  each treated as 0 when missing. Output tokens are not counted, matching how
  Claude Code itself reports context use from `current_usage`.

### Building the bar

- Count every file slice first, exactly as today.
- When a measured context exists:
  - `history = max(0, measured − sum of all other slices)`.
  - The history slice is labelled "Conversation history", `is_estimated`
    is false only if every other slice was counted exactly (an estimated
    file slice makes the difference an estimate too). The system prompt slice
    is a fixed estimate, so in practice the history slice is marked estimated
    while the measured total itself is exact.
  - The slice carries `usage`: `{input_tokens, cache_creation_input_tokens,
    cache_read_input_tokens}` from that turn.
  - The response gains `measured_context_tokens` (the sum) and `cache`
    (the same three-field breakdown).
  - If `measured < sum of other slices`, history is 0 and the response
    warning says the files counted here add up to more than the last turn's
    measured context, so they were probably edited after that turn.
  - With history ≥ 0, the bar's total equals the measured context, so
    nothing is counted twice.
- When no usable usage line exists, keep today's fallback (lines × 50,
  marked estimated, added on top) and set `measured_context_tokens` and
  `cache` to null.
- No session file: no history slice, both new fields null.

### Frontend

- Tooltip: when a slice has `usage`, show "Cache read", "Cache written" and
  "Uncached" lines under Tokens.
- Stats row: when `measured_context_tokens` is set, add
  "measured from last turn, N cached" next to the used figure.

### Docs

- `CLAUDE.md`, Claude parser step 8: describe the new rule.

## Acceptance

1. A session whose last assistant usage is `2 / 142388 / 86669` gives a
   measured context of 229,059, and the bar total equals 229,059 when the
   file slices sum to less than that.
2. History equals measured minus the other slices, never negative.
3. Sidechain lines and zero-usage lines are skipped in favour of the
   nearest earlier main-thread turn.
4. A line with only `input_tokens` (no cache fields) still works.
5. No usage anywhere: the old lines × 50 estimate, unchanged.
6. Tests for 1 to 5 in `backend/tests/test_claude_parser.py`, runnable with
   `python -m pytest backend/tests` from the repo root with no API key.
7. Windsurf, LangGraph and Langfuse tabs are unchanged.

## Out of scope

- The 8 KB tail can miss the last assistant line when that line is longer
  than 8 KB (a big tool call). Unchanged here.
- The context window stays fixed at 200,000, so a 1M-context session can
  show over 100%. Unchanged here.
- Langfuse cache fields (`input_cache_read` and similar) are not read.
