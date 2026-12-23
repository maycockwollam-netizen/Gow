# ADR-0010 — One loop for `Agent` and `AsyncAgent`

Status: **in progress** — slice 1 shipped: `agent/common.py` (17 shared
helpers) and `agent/loop_steps.py` (final-answer acceptance as an effect
generator with sync/async drivers).

## Context

`Agent` (threads, blocking) and `AsyncAgent` (`await`) implement the same
tool-calling loop twice. Measured on the current tree:

| Signal | Value |
|---|---|
| `agent.py` / `async_agent.py` | 2.2k / 2.0k lines |
| Identical lines (stripped) | ~1.5k (57% of the larger file) |
| `_run_loop` similarity | 76% over 238 lines |
| Methods >75% similar | 33, ~730 lines |

The drift is not hypothetical: `cancel()` had already diverged (25 vs 12
lines) and `_recall_memory` / `offer_execution_feedback` differ in behaviour,
not just style. Every loop fix must be applied twice and verified twice.

Why they were not merged so far: the loop interleaves three things that are
runtime-specific — `self._emit()` (sync call vs coroutine), tool execution
(`ThreadPoolExecutor` + `Future.result(timeout)` vs `asyncio.wait_for`) and
the cancellation primitives (`threading.Event` vs `asyncio.Event`).

## Options

**A. Async core, sync wrapper.** Write the loop once as `async def`; `Agent`
runs it through `asyncio.run()` (or a dedicated loop thread). Smallest code
surface, but it changes sync semantics: a sync `run()` would now need an
event loop, and blocking tools would have to be pushed to threads anyway.

**B. Generator state machine.** The shared loop is a generator that yields
"effects" (`emit`, `run_tool`, `sleep`); each agent drives it and performs
the effect with its own runtime. No event loop requirement for sync, and the
decision logic exists once. Higher wiring cost per loop step.

**C. Code generation.** Keep one template, generate both files. Guarantees
parity but adds a build step and makes debugging generated code harder.

**D. Shared pure helpers only (status quo, incremental).** Move everything
that is neither `await` nor `emit` into `AgentLoopCommon`; accept that the
loop skeleton stays duplicated.

## Decision

Adopt **D now, B as the target**.

D is shipped: `bootstrap.apply_shared_config` (constructor derivation),
`common.AgentLoopCommon` (17 runtime-agnostic helpers) and
`orchestrator.py` (pure decisions). This is safe, reviewable and already
removed ~1.1k lines of duplication.

B is the next step, gated on the acceptance criteria below, because it is
the only option that removes the loop duplication **without** forcing an
event loop into the sync path (A) or a codegen step (C).

## Migration plan for B

1. ~~Define `LoopEffect` and driver~~ — done for `emit` / `verify` /
   `verification_failed` / `escalate` / `raise_not_verified` in
   `agent/loop_steps.py` (see `accept_final_answer` + `drive`).
2. Port the rest of `_run_loop` step by step (tool batch, `call_llm`,
   compaction, budget, inbox drain), one PR per step. Each step is a generator
   in `loop_steps.py`; the agent classes keep only the drivers.
3. `Agent._run_loop` performs each effect synchronously; `AsyncAgent._run_loop`
   awaits it. Both keep their existing public behaviour and events.
4. Port `_run_with_guard`, `_execute_tool_calls*` and the memory/journal
   effect sites in later slices, one PR each.
5. Delete the duplicated helpers that B absorbs.

## Acceptance criteria (any slice)

- `pytest -q` green, including `tests/test_agent_async_parity.py`.
- Event sequences identical for the same script, per the parity test.
- No new thread or task per iteration; sync still runs without an event loop.
- `mypy` and `ruff` clean; architecture baseline regenerated deliberately.

## Consequences

- Until B lands, `AgentLoopCommon` is the only place that may hold shared
  loop logic, and it must stay free of `emit`/`await`.
- Any new loop feature must be added to both agents *and* the parity test —
  otherwise the drift this ADR documents comes back.
