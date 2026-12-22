<!-- generated-by: mediathek-assistant/review@0.5.0 -->
# §17 review, round 1 — Tracing per node and a cost tally the comparison can use

**What changed.** Every run now shows what it cost per node and model, its Langfuse trace is readable per node, and one stderr line says when the trace could not be sent.

**Verdict.** rework — 8 findings need rework, 4 of them your decision.

**You.** Decide F2, F3, F4 and F8 (a letter each is enough, for example "17: all a"); the other four are mechanical.

verdict: rework
tier: reviewed
reviewed-commit: 6d7393ca9b6569f3692b83010946f844f46c9f15
round: 1
sampled: no
run: auto
live-check: owed
diff-read: not-needed

## Findings

**F1 · MEDIUM** `src/mediathek/cli.py:468-471` — with stdout and stderr merged (`> out.txt 2>&1`), the "trace not sent" line comes before the command's output, but B11 says "after its output". Redirected stdout is buffered and nothing flushes it before the check. A consumer of piped `--json` also waits for the check. The tests use `capsys`, which hides this.
Needs rework: call `sys.stdout.flush()` before `trace_problem()`, with a test that stdout was flushed before the check ran.

**F2 · MEDIUM** `src/mediathek/tracing.py:136`, `README.md` ("the command ends with one line on stderr") — with the real SDK, the B11 line is neither the only line on stderr nor the last. The SDK adds its own at exit: `Failed to export spans batch due to timeout, max retries or shutdown.` (host unreachable) or `Failed to export spans batch code: 401, reason: Unauthorized` (keys rejected). `main` already prints both, so the noise is not new, but B11 ("prints one line"), AC7 ("exactly the B11 line"), the README and the plan's live-check step 5 ("Stderr ends with") are not true as written. The tests replace the client and cannot see it.
Needs decision:
a) flush the client before the check, so the SDK's lines come first and the B11 line is last; the wait at exit moves forward · b) as a, and also silence the SDK's exporter log, so exactly one line appears · c) keep the code; correct the README and the expected live-check result
Recommend a: "ends with" becomes true and no diagnostic is hidden.

**F3 · MEDIUM** `src/mediathek/tracing.py:136` — the check can delay the command's exit far beyond the 5 s the plan states. The SDK's client retries 408, 409, 429 and 5xx twice and honours `Retry-After` up to 60 s each time, so the worst case is over 120 s. With `Retry-After: 8`, `main` returned after 17.1 s. The intent says an outage "never fails or slows a run".
Needs decision:
a) make the same GET without retries (`client.api.projects.get(request_options={"max_retries": 0})`), keeping the "no projects" rule · b) accept it and correct the plan's bound
Recommend a: tried against a loopback 429, it made one request and returned in 0.1 s. It is a decision because the plan names `auth_check()`, which has no such option.

**F4 · LOW** `src/mediathek/config.py:56` — `MEDIATHEK_MODEL_PRICES` accepts `Infinity` and `1e999`. `--json` then prints `"cost_usd": Infinity` (or `NaN` with 0 input tokens), which is not valid JSON, and the text shows `$inf` or `$nan`. `NaN` is already rejected. AC2 makes malformed JSON a settings error, and `Infinity` is not JSON.
The first reading called this mechanical (AC2; B6 allows only a number or null). The second reading called it a decision, because the plan names `NonNegativeFloat` literally. In doubt, it is a decision.
Needs decision:
a) use a finite, non-negative price type, for example `Annotated[float, Field(ge=0, allow_inf_nan=False)]`, and add `{"x": [Infinity, 2]}` and `{"x": [1e999, 2]}` to the bad-value test · b) keep `NonNegativeFloat`
Recommend a: `--json` then always stays valid JSON.

**F5 · MEDIUM** `src/mediathek/tracing.py:110` and `:143` — a password in `LANGFUSE_HOST` is printed on stderr, for example `trace not sent: Langfuse at http://user:hunter2@127.0.0.1:9 could not be reached`. The spec allows "the host" and no key. It is not CRITICAL: the value is the user's own, shown locally, in an unusual setup. `mediathek config` prints the same value on `main`; that is outside this intent.
Needs rework: keep the host without its userinfo in `_built` (scheme, host, port and path stay), still pass the full URL to `Langfuse(...)`, and test it with a sentinel password.

**F6 · HIGH** `src/mediathek/graph.py:109` — the code is right, but no test proves a reader's spend line carries the hit's position (B1). Using the brief's number instead (mutant G7) passes the full suite, because the two are equal in every fixture. The plan's AC1 says "a wrong position source" must fail.
Needs rework: in the `spend` test, give one brief two hits that are read, so position and brief differ.

**F7 · LOW** `src/mediathek/cli.py`, `nodes.py:192`, `run_stats.py:120`, `graph.py:131` — smaller behaviours no test proves. The code is right in each.
- Control characters in a model id or the host are cleaned from the output (L6b to L6g), and from `--json`'s `spend`, where cleaning depends on `mode="json"` (L5a to L5c; without it an ESC stays in).
- JSON `seconds` has 3 decimals (N2), and `plan --json` keeps `latency_s` at 1 decimal (R5).
- The root trace output holds the worker results when there is no answer (G12b).
Needs rework: add tests that kill L5a to L5c, L6b to L6g, N2, R5 and G12b.

**F8 · MEDIUM** `src/mediathek/tracing.py:116-143` — a failed export is not reported when the host is up and accepts the keys (second reading). With `GET /api/public/projects` answering 200 and the trace upload answering 400, `trace_problem()` returned `None`; only the SDK's own line showed the failure. B11 says the line is printed when "the export fails". The approved plan ("Assumptions I made") and the README say this case is not reported, and I6 lets the plan choose the mechanism, so the code follows the plan but not B11's sentence.
Needs decision:
a) accept the gap, as the plan states, and amend B11's sentence in the spec · b) detect the export's result, for example with a wrapping span exporter
Recommend a: the SDK still prints its own line in that case, and b adds a mechanism that depends on SDK internals.

Nits: imports in `synthesis.py`, `test_graph.py` and `test_nodes.py` were reflowed to one name per line for no reason. `run_stats.py` adds a fourth private `_Frozen` base.

## The change

- `src/mediathek/spend.py` (new) — the run tally (moved unchanged from `state.py`), one spend line per node instance, cost from prices, the per-node summary and its text (B1, B2, B4, B5, B6).
- `src/mediathek/run_stats.py` (new) — the numbers `ask`, `plan` and `research` report, now with `cost_usd` and `spend` (B6, B7, B8). `RunStats` moved here from `baseline.py`; the CLI's stats helpers became typed models with the same wording.
- `src/mediathek/state.py` — loses the tally, gains `GraphState.spend`, merged by adding (B2).
- `src/mediathek/nodes.py` — `with_spend` wraps a node, times it and adds a line built from the node's own tally (B1).
- `src/mediathek/graph.py` — every model-calling node is wrapped. The trace gets the `command`, and its output is the answer, or else the plan and worker results (B1, B9).
- `src/mediathek/baseline.py` — one `baseline` spend group with its cost, `command: ask` in the trace, and model calls named by model id (B8, B9, B10).
- `src/mediathek/cli.py` — prints the `Spend:` block, the cost suffix, the JSON fields and the "trace not sent" line (B6, B7, B8, B11). Dispatch moved into `_run`.
- `src/mediathek/config.py`, `.env.example` — a price per model, replaceable with `MEDIATHEK_MODEL_PRICES` (B3).
- `src/mediathek/tracing.py` — position, goal and JSON in the spans; the check after the run (B9, B11).
- `src/mediathek/answering.py`, `synthesis.py` — import changes only (plan step 1).
- `scripts/intent-check-lib.mjs` and its test, `tests/test_architecture.py`, `docs/architecture.md`, `CLAUDE.md` — list the two new core modules (plan, "Kit bookkeeping").
- `README.md` — the local Langfuse section (B12) and a short cost section (not in the plan; disclosed).
- `tests/**` — tests for the above; `conftest.py` clears the tracing record between tests.
- `intents/17-…/metadata.yml`, `plan.md` — status, auto fields and Progress.

## Read before approving

These are the 9 hunks on Reviewed paths. No HIGH finding has been fixed in this run yet.

- `.env.example:14-22`

```diff
@@ -14,6 +14,9 @@ LANGFUSE_SECRET_KEY=
 # MEDIATHEK_MODEL_STRONG=claude-sonnet-5-5
 # Cheap model: workers.
 # MEDIATHEK_MODEL_CHEAP=claude-haiku-5-5
+# USD per million [input, output] tokens per model id, as JSON; replaces the whole table. Used
+# for the cost line only: a model without a price is shown as `$?`.
+# MEDIATHEK_MODEL_PRICES={"claude-sonnet-5-5":[2.0,10.0],"claude-haiku-5-5":[0.1,0.5]}
 # Parallel workers, 1 to 5.
 # MEDIATHEK_MAX_WORKERS=5
 # Verifier loops, 1 to 2.
```

  Documents the new setting, commented out, with the defaults B3 names. It adds no secret. Second reading: agrees.

- `scripts/intent-check-lib.mjs:181-187`

```diff
@@ -181,7 +181,7 @@ const TEST_RE = [
 // untrusted subtitle text, the external-API citizen rules (api) and the prompts.
 // config, tracing and cli are plumbing and not core. §1 names these files before
 // most of them exist, so the first intent to create one meets the rule.
-export const CORE_CODE = [/^src\/mediathek\/(state|subtitles|search|answering|api|nodes|graph|baseline|synthesis)\.py$/, /^src\/mediathek\/prompts\//];
+export const CORE_CODE = [/^src\/mediathek\/(state|subtitles|search|answering|api|nodes|graph|baseline|synthesis|spend|run_stats)\.py$/, /^src\/mediathek\/prompts\//];
 
 const isTest = (p) => TEST_RE.some((re) => re.test(p));
 const isCoreCode = (p) => CORE_CODE.some((re) => re.test(p)) && !isTest(p);
```

  Makes the check stricter: the two new modules count as core code. Dropping either name fails the kit test (M1a, M1b). Second reading: agrees.

- `src/mediathek/config.py:1-11`

```diff
@@ -1,10 +1,11 @@
 """The one typed settings object: every limit, model name and credential lives here."""
 
+import json
 from pathlib import Path
-from typing import Any
+from typing import Annotated, Any
 
-from pydantic import Field, SecretStr, field_validator
-from pydantic_settings import BaseSettings, SettingsConfigDict
+from pydantic import Field, NonNegativeFloat, SecretStr, field_validator
+from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict
 
 from mediathek import __version__
 
```

  Imports for the next two hunks; no new dependency. Second reading: agrees.

- `src/mediathek/config.py:49-63`

```diff
@@ -48,6 +49,15 @@ class Settings(BaseSettings):
     # Cheap: workers.
     model_cheap: str = "claude-haiku-5-5"
 
+    # §17 B3: USD per million (input, output) tokens per model id, from the Claude API model
+    # table (cached 2026-11-03). Haiku's is the rate for prompts up to 100K tokens ($0.50 /
+    # $2.50 beyond), far above this project's calls (spec I4). NoDecode: the validator below
+    # parses the JSON, so malformed input is a settings error like any other.
+    model_prices: Annotated[dict[str, tuple[NonNegativeFloat, NonNegativeFloat]], NoDecode] = {
+        "claude-sonnet-5-5": (2.00, 10.00),
+        "claude-haiku-5-5": (0.10, 0.50),
+    }
+
     max_workers: int = Field(default=5, ge=1, le=5)
     max_verifier_loops: int = Field(default=2, ge=1, le=2)
     run_token_budget: int = Field(default=200_000, gt=0)
```

  The two prices match the spec's quoted source, and tests fail if a price or the ≥ 0 rule changes (C1, C2). It still accepts `Infinity`: F4. Second reading: objects: an infinite price is accepted (F4). Correct otherwise.

- `src/mediathek/config.py:104-119`

```diff
@@ -94,6 +104,16 @@ class Settings(BaseSettings):
         default="https://cloud.langfuse.com", validation_alias="LANGFUSE_HOST"
     )
 
+    @field_validator("model_prices", mode="before")
+    @classmethod
+    def _prices_from_json(cls, value: Any) -> Any:
+        if not isinstance(value, str):
+            return value
+        try:
+            return json.loads(value)
+        except json.JSONDecodeError as error:
+            raise ValueError(f"MEDIATHEK_MODEL_PRICES: not valid JSON ({error})") from error
+
     @field_validator(
         "anthropic_api_key", "langfuse_public_key", "langfuse_secret_key", mode="before"
     )
```

  Turns malformed JSON into a normal settings error that names the variable (AC2). Credential handling below it is unchanged. Second reading: agrees.

- `src/mediathek/tracing.py:1-22`

```diff
@@ -1,10 +1,22 @@
-"""Tracing adapter: the LangChain callbacks for one run, off without Langfuse keys."""
+"""Tracing adapter: the LangChain callbacks for one run, off without Langfuse keys, and what
+their spans carry and whether the trace could be sent."""
+
+from contextlib import suppress
+from typing import Any
+from uuid import UUID
 
 from langchain_core.callbacks import BaseCallbackHandler
 from langfuse import Langfuse
+from langfuse.api.core.api_error import ApiError
 from langfuse.langchain import CallbackHandler
+from pydantic_core import to_jsonable_python
 
+from mediathek.answering import ReadTask
 from mediathek.config import Settings
+from mediathek.state import WorkerTask
+
+# The host and client of the latest handler built, until `trace_problem` takes them.
+_built: tuple[str, Langfuse] | None = None
 
 
 def tracing_enabled(settings: Settings) -> bool:
```

  Imports, and a record of the latest client. The adapter imports only core modules and its own libraries, as the layer rule allows. The rule for when tracing is on is unchanged. Second reading: agrees.

- `src/mediathek/tracing.py:24-94`

```diff
@@ -12,6 +24,71 @@ def tracing_enabled(settings: Settings) -> bool:
     return settings.langfuse_public_key is not None and settings.langfuse_secret_key is not None
 
 
+def _task_metadata(inputs: object) -> dict[str, Any]:
+    """What tells parallel instances apart in a trace: the position and the brief's goal."""
+    if isinstance(inputs, WorkerTask):
+        return {"position": inputs.position, "goal": inputs.brief.goal}
+    if isinstance(inputs, ReadTask):
+        return {"position": inputs.entry.position, "goal": inputs.goal}
+    return {}
+
+
+class ReadableRuns(BaseCallbackHandler):
+    """A callback mixin (§17 B9): worker and reader runs carry `position` and `goal`, and
+    inputs and outputs go on as JSON types, never Python objects.
+
+    It goes ahead of the real handler in the bases. Tracing never fails a run: a value that
+    can't be converted goes on untouched, and an error in the handler's hook is dropped.
+    """
+
+    def on_chain_start(
+        self,
+        serialized: dict[str, Any] | None,
+        inputs: Any,
+        *,
+        run_id: UUID,
+        parent_run_id: UUID | None = None,
+        tags: list[str] | None = None,
+        metadata: dict[str, Any] | None = None,
+        **kwargs: Any,
+    ) -> Any:
+        with suppress(Exception):
+            extra = _task_metadata(inputs)
+            if extra:
+                metadata = {**(metadata or {}), **extra}
+        with suppress(Exception):
+            inputs = to_jsonable_python(inputs)
+        with suppress(Exception):
+            return super().on_chain_start(
+                serialized,  # type: ignore[arg-type]  # Langfuse takes None
+                inputs,
+                run_id=run_id,
+                parent_run_id=parent_run_id,
+                tags=tags,
+                metadata=metadata,
+                **kwargs,
+            )
+
+    def on_chain_end(
+        self,
+        outputs: Any,
+        *,
+        run_id: UUID,
+        parent_run_id: UUID | None = None,
+        **kwargs: Any,
+    ) -> Any:
+        with suppress(Exception):
+            outputs = to_jsonable_python(outputs)
+        with suppress(Exception):
+            return super().on_chain_end(
+                outputs, run_id=run_id, parent_run_id=parent_run_id, **kwargs
+            )
+
+
+class _Handler(ReadableRuns, CallbackHandler):
+    """The Langfuse handler with readable runs."""
+
+
 def _make_handler(settings: Settings) -> BaseCallbackHandler:
     """Build the Langfuse handler for the installed SDK (v4-style API).
 
```

  Adds `position` and `goal`, and sends JSON instead of Python objects (B9). The spans a loopback server received confirm it, and errors in these two hooks cannot fail a run. The new `type: ignore` is justified: Langfuse's own signature accepts `None`. Second reading: agrees; it ran the real handler on a small graph and saw the right `position` and `goal`, JSON throughout and no key in any span.

- `src/mediathek/tracing.py:99-114`

```diff
@@ -22,14 +99,16 @@ def _make_handler(settings: Settings) -> BaseCallbackHandler:
     """
     assert settings.langfuse_public_key is not None
     assert settings.langfuse_secret_key is not None
+    global _built
     public_key = settings.langfuse_public_key.get_secret_value()
     # base_url, not host: the SDK lets LANGFUSE_BASE_URL in the environment beat `host`.
-    Langfuse(
+    client = Langfuse(
         public_key=public_key,
         secret_key=settings.langfuse_secret_key.get_secret_value(),
         base_url=settings.langfuse_host,
     )
-    return CallbackHandler(public_key=public_key)
+    _built = (settings.langfuse_host, client)
+    return _Handler(public_key=public_key)
 
 
 def run_callbacks(settings: Settings) -> list[BaseCallbackHandler]:
```

  Keeps the client so it can be checked after the run; keys go where they went before. The host is stored as configured, including any password: F5. Second reading: agrees.

- `src/mediathek/tracing.py:116-143`

```diff
@@ -37,3 +116,28 @@ def run_callbacks(settings: Settings) -> list[BaseCallbackHandler]:
     if not tracing_enabled(settings):
         return []
     return [_make_handler(settings)]
+
+
+def trace_problem() -> str | None:
+    """The line saying the latest run's trace was not sent, or None (§17 B11). It never raises.
+
+    Interpretation (spec I6): the SDK reports no flush result and the exporter only logs its
+    failure, so this asks the trace's own host whether it is there and takes the keys. An
+    export that fails while both hold is not reported; any other failure, a 5xx or "no project
+    found" among them, reads as `could not be reached`.
+    """
+    global _built
+    built, _built = _built, None
+    if built is None:
+        return None
+    host, client = built
+    reason = "could not be reached"
+    try:
+        if client.auth_check():
+            return None
+    except ApiError as error:
+        if error.status_code in (401, 403):
+            reason = "rejected the keys"
+    except Exception:  # anything else: not reached
+        pass
+    return f"trace not sent: Langfuse at {host} {reason}"
```

  One authenticated GET to the trace's own host gives B11's two reasons, proven by tests and by loopback runs. Open on this hunk: F2 (the SDK's extra lines), F3 (delay) and F5 (password). Second reading: objects twice: the check can hold up the exit (F3; it measured 12.0 s with `Retry-After: 6`), and a failed export goes unreported when the host is up (F8). The 401/403 mapping, the clearing of the record and "never raises" are right.

## Live check

- owed: rule 1 (`cli.py`, `tracing.py`, `graph.py`, `nodes.py`, `baseline.py`), and rule 3 for how Langfuse shows the trace. Run it after the rework.
- steps, all in the worktree (a command-line tool, no dev port):
  1. [agent] Open <https://langfuse.com/self-hosting> from the README and look for the Docker Compose guide — you should see: the page loads and leads to a compose file.
  2. [owner only — needs a real Anthropic key and a Langfuse account and keys] Start a local Langfuse as the README says, put its keys and `LANGFUSE_HOST=http://localhost:3000` in the worktree's `.env`, then run `uv run mediathek research "<question>"` for each of: "Welche ZDF-Sendungen gibt es über das Bienensterben?", "Welche Dokumentationen und Reportagen gibt es über Leuchttürme an der Nord- und Ostsee?", "Gibt es Beiträge über die Restaurierung der Gorch Fock?" — you should see: a `Spend:` block whose calls and tokens add up to the stats line, a plausible cost (Sonnet 2/10, Haiku 0.1/0.5 USD per million), and no `trace not sent` line.
  3. [owner only — the traces are in your Langfuse account] Open each `mediathek-graph` trace — you should see: metadata `command: research`; the plan in `planner`; overlapping `search_worker` spans with `position`, `goal` and results as fields; `subtitle_reader` spans with quotes; the `synthesiser`'s answer; model calls named `claude-sonnet-5-5` and `claude-haiku-5-5`. Note whether Langfuse's own cost matches.
  4. [owner only — needs the real key] `uv run mediathek ask "Welche ZDF-Sendungen gibt es über das Bienensterben?"` — you should see: a cost at the end of the stats line, and a `mediathek-baseline` trace with `command: ask`.
  5. [owner only — needs the real key and your Langfuse] Stop the containers and run one `research`, then `echo $?` — you should see: `trace not sent: Langfuse at http://localhost:3000 could not be reached` and exit code 0. Where the line stands among the SDK's own lines depends on F2. Start Langfuse again, set a wrong secret key and repeat — you should see: `rejected the keys`.

## Not checked

- How a real Langfuse server displays the trace (I5); I saw only what is sent.
- A real model run: real costs, real latencies, real `usage_metadata`.
- The two prices against Anthropic's current price page; they match the spec's quoted table only.
- The README's Langfuse link (no outside request was made).
- Model calls named by model inside one real graph run. I checked `make_model`'s output through `bind_tools`, with the reply faked.
- An export that fails while the host is up and the keys are accepted: not reported by design, and the README says so.
- The implementer's "34 mutants, each killed" and the two earlier 90 s timeouts in `scripts/deliver.test.mjs`.

---
Evidence: what the verdict rests on.

## Passes

| # | Pass | Result |
| --- | --- | --- |
| 1 | Intent and plan match | pass (`_run` and the README cost section are extra, small and disclosed; the code moves are moves) |
| 2 | Type check | pass |
| 3 | Behaviour against the spec | findings (F1 to F5, F8). B1 to B10 and B12 are met, apart from F4 on B3; B11 is met except for F1, F2, F3, F5 and F8. AC9 is the live check |
| 4 | Tests prove the behaviour, not only pass | findings (F6, F7): 109 mutants, 91 killed, 18 survived. The tests prove most of the behaviour, not all of it |
| 5 | Conventions | findings (F5) |
| 6 | Numbers in prose | findings (F3, the plan's 5 s bound). Reproduced: 1022 pytest and 679 kit tests; `state.py` 477, `cli.py` 476, `baseline.py` 490 lines |
| 7 | Documentation | findings (F2, one README sentence) |
| 8 | Guardrails and hygiene | pass: lint, format and mypy clean, no new dependency, only junk keys in tests. New disable comments in `src/`: one `type: ignore` and one `noqa: RUF001` for B6's `×`, both justified |
| 9 | Repository-specific footguns | pass: the offline payload test shows no sampling parameter and no `name` |
| 10 | Architecture | pass: principles 1, 3, 4, 6, 8 and 9 hold as the plan argued |

## Type check

```
type-check: PASS (intent 17, feature)
  note:  30 file(s), 1778 line(s) changed outside intents/.
```

Exit code 0.

## Mutants

Every survivor passed the full pytest suite. "Expected kill" means the rework should kill it. "Equivalent" means no product behaviour changes, so no test is asked for.

| Mutant | Result |
| --- | --- |
| G7 `graph.py:109`: `task.entry.position` → `task.entry.brief` | survived; expected kill (F6) |
| L5a `cli.py:253`: `run.stats.model_dump(mode="json")` → `run.stats.model_dump()` | survived; expected kill (F7) |
| L5b `cli.py:320`: `stats.model_dump(mode="json")` → `stats.model_dump()` | survived; expected kill (F7) |
| L5c `cli.py:393`: `stats.model_dump(mode="json")` → `stats.model_dump()` | survived; expected kill (F7) |
| L6b `cli.py:288`: `_clean(stats.line())` → `stats.line()` | survived; expected kill (F7) |
| L6c `cli.py:294`: `print(_clean(stats.line()), file=sys.stderr)` → `print(stats.line(), file=sys.stderr)` | survived; expected kill (F7) |
| L6d `cli.py:353`: `print(_clean(stats.line()), file=sys.stderr)` → `print(stats.line(), file=sys.stderr)` | survived; expected kill (F7) |
| L6e `cli.py:401`: `[_clean(row) for row in spend_block(stats.spend)]` → `spend_block(stats.spend)` | survived; expected kill (F7) |
| L6f `cli.py:402`: `stats_line = _clean(stats.line())` → `stats_line = stats.line()` | survived; expected kill (F7) |
| L6g `cli.py:471`: `print(_clean(problem), file=sys.stderr)` → `print(problem, file=sys.stderr)` | survived; expected kill (F7) |
| N2 `nodes.py:192`: `round(time.monotonic() - started, 3)` → `time.monotonic() - started` | survived; expected kill (F7) |
| R5 `run_stats.py:120`: `latency_s=round(latency_s, 1)` → `latency_s=latency_s` | survived; expected kill (F7) |
| G12b `graph.py:131`: `state.get("worker_results", ())` → `()` | survived; expected kill (F7) |
| G2 `graph.py:87`: `_model_id(model, strong)` → `_model_id(model, cheap)` | survived; equivalent: the fallback is unused, `make_model`'s models always have an id |
| G5 `graph.py:115`: `_model_id(writing, strong)` → `_model_id(writing, cheap)` | survived; equivalent, as G2 |
| N6 `nodes.py:188`: delete the `@functools.wraps(body)` line | survived; equivalent as far as the suite shows: the graph runs the same without it |
| C4 `config.py:115`: `raise ValueError(…) from error` → `raise` | survived; equivalent: still a settings error naming `model_prices` |
| K6a `tracing.py:55`: `with suppress(Exception):` → `with suppress():` | survived; equivalent: a guard around plain attribute reads |
| S1 to S16 `spend.py` (22): prices swapped, `/1e6` dropped, unpriced as 0, grouping, order, sums, longest seconds, text formats, `ge=0` limits | killed by `test_spend.py` |
| R1, R2, R3a, R3b, R4a, R4b, R6 `run_stats.py` (7): node name, seconds, cost, suffix, rounding | killed by `test_run_stats.py` |
| R3c `run_stats.py:138`: `cost_usd=None` in `research_stats` | killed by `test_cli.py` (full suite) |
| N1, N3, N4, N5 `nodes.py` (4): clock start, position, counts, `spend` dropped | killed by `test_nodes.py` |
| G1, G3, G4, G6, G8, G9, G10a to G10d, G11 to G15 except G12b `graph.py` (15): model ids, worker position, each node unwrapped, root output, command | killed by `test_graph.py` |
| T1 `state.py:477`: the adding reducer replaced by "keep the last" | killed by `test_graph.py` |
| C1a, C1b, C2a, C2b, C3 `config.py` (5): prices, ≥ 0, JSON parsing | killed by `test_config.py` |
| K1a to K1d, K2 to K5, K6b to K6e, K7 to K10, K11a to K11c, K12 to K14 `tracing.py` (22): metadata, conversion, guards, the record, reasons, host, base order | killed by `test_tracing.py` |
| B1, B2, B3a, B3b `baseline.py` (4): run name, prices, `command` | killed by `test_baseline.py` |
| L1 to L4, L6a, L7, L8, L9 `cli.py` (8): suffix, block placement, cleaning in `ask`, stderr, exit code, check order | killed by `test_cli.py` |
| M1a, M1b `scripts/intent-check-lib.mjs:184`: drop `spend`, drop `run_stats` | killed by `intent-check-lib.test.mjs` |

## Verified myself vs. taken on trust

- **verify, run in parts:** `ruff check` clean; `ruff format --check` clean (170 files); `mypy` clean (47 source files); `pytest` 1022 passed; every kit test through the coordinator's `kit.sh`, 679 of 679 passed. All exited 0. I did not run `npm run verify` as one command.
- **`npm run check:intent`:** PASS, exit 0. `npm run size:baseline` prints `{}`. `npm run sdlc:scan -- --sample-due auto --exclude 17` prints `sampled: no`.
- **Mutants:** one at a time, with an assertion that the file differed and a restore from a byte copy. My first pass over all files except `spend.py` and `run_stats.py` overlapped with itself in the worktree, so I discarded it and repeated those mutants strictly one after another. The table holds only valid runs.
- **The real CLI and the real Langfuse SDK against a fake server on 127.0.0.1,** with fake models and a fake search client:
  - `research` sent one `mediathek-graph` trace with the question as input, the answer as output, `command`, and `position` and `goal` on workers and readers. My sentinel keys were not in it.
  - With slowed fake models, the 3 worker spans overlapped, and so did the 3 reader spans.
  - Closed port, 401, 503, 429 and a host that never answers all gave the right reason, exit code 0 and no traceback. `main` returned after 3.6, 1.2, 4.1, 17.1 and 5.7 s.
  - Merged output showed F1. The same probe on `main`'s code showed the SDK's exit lines of F2.
- **Newly sent to Langfuse:** `command`, `position`, `goal`, each node's spend line, and one authenticated GET to the same host. The root output is smaller than before.
- **Code moves:** `Tally` and `add_tallies` are byte-identical to `main`; `RunStats` keeps its fields and adds the two planned ones.
- **State of the worktree:** `git status --short` is empty at `6d7393c`. No real model, MediathekViewWeb or Langfuse call was made.
- **Taken on trust:** the prices' source table, the implementer's own mutant count and timeouts, and that a real Langfuse behaves like my fake server.

**Coordinator, re-run**, at `6d7393c` on 2026-12-22:
- **Coordinator, re-run:** verify, in parts: `ruff check` clean; `ruff format --check`, 170 files; `mypy`, 47 files; `pytest`, 1022 passed; kit tests, 679 of 679 passed. Matches.
- **Coordinator, re-run:** `npm run check:intent`: PASS, 30 files, 1778 lines. Matches.
- **Coordinator, re-run:** all 18 surviving mutants, each against the full pytest suite in a scratch copy of the commit: all survived, 1022 passed each. Matches. The same harness passed unmutated, and a control mutant (`spend.py:97`, `/ 1e6` to `/ 1e5`) failed 15 tests, so it does detect mutants.
- **Coordinator:** the second reading was done by a fresh reviewer that saw only the spec, the plan and the Reviewed-path hunks. F2's extra SDK lines were seen by both readers.
