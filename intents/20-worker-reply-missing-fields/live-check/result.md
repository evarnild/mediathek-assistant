# Live check: §20, a worker reply with neither `hits` nor `confidence`

- Commit checked: `c8ac5e93ec36b67c290704252bc523b67c82582a` (worktree HEAD, clean before and after)
- Date: 2026-12-22
- Step 1 ran the real worker and the real Anthropic SDK against a stub server on 127.0.0.1 with a fake key. `stub.py` is copied unchanged from the brief. Anthropic and Langfuse variables were unset for the run, and LangSmith tracing was off.

| Step | Tag | Did | Saw | Result | Files |
| --- | --- | --- | --- | --- | --- |
| 1, `twice` | agent | Ran `stub.py twice` from the worktree root; the stub cuts off both replies | Two requests, both as expected; `hits 0`; one gap, naming the output cap; exit code 0 (output 1 below) | pass | `stub.py`, `step-01-twice.txt` |
| 1, `recover` | agent | Ran `stub.py recover` from the worktree root; the stub's second reply is valid | Two requests, both as expected; `hits 1 gaps ()`; exit code 0 (output 2 below) | pass | `stub.py`, `step-01-recover.txt` |
| 2 | owner only | Nothing | Nothing. Reason: paid Anthropic calls and live MediathekViewWeb requests, no sandbox | not done (owner only) | none |
| 3 | owner only | Nothing | Nothing. Reason: as step 2 | not done (owner only) | none |
| 4 | owner only | Nothing | Nothing. Reason: needs the owner's Langfuse instance and the traces of steps 2 and 3 | not done (owner only) | none |
| 5 | owner only | Nothing | Nothing. Reason: needs the output of steps 2 and 3 | not done (owner only) | none |

Output 1, `twice`:

```text
[('claude-haiku-5-5', 600, {'type': 'disabled'}), ('claude-haiku-5-5', 600, {'type': 'disabled'})]
hits 0 gaps ('worker 1: no valid result after 2 attempts: reply: cut off at the output cap of 600 tokens',)
exit code: 0
```

Output 2, `recover`:

```text
[('claude-haiku-5-5', 600, {'type': 'disabled'}), ('claude-haiku-5-5', 600, {'type': 'disabled'})]
hits 1 gaps ()
exit code: 0
```

Not shown by step 1: how the real model behaves. The stub scripts both replies, so whether real replies still hit the cap is for steps 2 to 4.
