# Reflection · editable draft

The design assigns language interpretation to Gemini and keeps scoring and permissions in Python. A reviewer can trace a result back to the fields that earned points. Keeping simulated messages and lead updates in one SQLite transaction makes replay behavior easy to demonstrate. The trade-off is that another writer may wait while a model request runs.

The offline walkthrough tests the application flow. It cannot establish multilingual understanding or confidence calibration. The 40 cases cover important edge conditions but cannot represent the full variety of real enquiries. Contact matching depends on shared identifiers. A quoted phrase is useful evidence, but it cannot guarantee that every extracted value is correct.

Both prompts found all nine Hot leads, but V1 offered consultations directly to only two. V2 offered all nine, averaging 1.28 seconds per scenario versus 1.55 for V1. Estimated cost rose from $0.000229 to $0.000252 per lead at standard rates. This small experiment supports V2 for routing. It does not establish a durable latency advantage. Both prompts incorrectly treated “we” as evidence of approval authority in one case.

Next steps would include a larger independently labelled test set, reviewer feedback on mistaken handovers and a transactional outbox before sending real messages.

**Personalize before submitting**

- A design decision I can explain from my own review — [add your example].
- A result that changed my thinking — [add an observed result or remove].
- My first improvement with another day — [choose and explain].
