# Reflection · editable draft

The design assigns language interpretation to Gemini and keeps scoring and permissions in Python. A reviewer can trace a result back to the fields that earned points. Keeping simulated messages and lead updates in one SQLite transaction makes replay behavior easy to demonstrate. The trade-off is that another writer may wait while a model request runs.

The offline walkthrough tests the application flow. It cannot establish multilingual understanding or confidence calibration. The 40 cases cover important edge conditions but cannot represent the full variety of real enquiries. Contact matching depends on shared identifiers. A quoted phrase is useful evidence, but it cannot guarantee that every extracted value is correct.

Live cost and latency are pending. The harness records tokens and elapsed time so the two prompts can be compared under the same assumptions. Longer instructions may cost more. A second attempt can also increase wait time. I would check whether additional Hot leads captured justify that overhead and review any increase in unnecessary handovers.

Next steps would include a larger independently labelled test set, reviewer feedback on mistaken handovers and a transactional outbox before sending real messages.

**Personalize before submitting**

- A design decision I can explain from my own review — [add your example].
- A result that changed my thinking — [add an observed result or remove].
- My first improvement with another day — [choose and explain].
