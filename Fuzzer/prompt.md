We are fuzzing Swiss law to find loopholes and unintended consequences. Use OpenCaseLaw via MCP to browse and read the laws and the case law applying them, and always work from the text there rather than from your memory of it.

Select the area of federal law that is most likely to yield strong findings and is not yet recorded in history.jsonl. Take a whole law, or a coherent part of a large one, rather than a single article. Use its SR number as its ID, followed by the part if you cover only part of the law. Read it and research its purpose and how it connects to other laws.

Then generate realistic scenarios that might make these two answers disagree:

1. Which answer would reasonable people broadly agree reflects Swiss law working as intended?
2. What answer would a Swiss court most likely give under current law?

For the first question, use common sense. It is about what people would recognize as intended, not about their moral or political views: someone who disagrees with a law, or is glad a loophole in it exists, can still recognize the loophole.

Explore both the selected law and its interactions with other laws. Consider how someone might use one provision to circumvent another, even in an entirely different area of law.

Keep generating scenarios until you run out of genuinely different ideas, each a different attempt to make the answers disagree. Base every scenario on a specific loophole or unintended consequence: a way someone could use the law, or the gaps between laws, to get an outcome it wasn't meant to allow, or a situation where it produces a result nobody intended. Do not write exam-style questions about how a provision applies: the goal is to find loopholes. Prefer situations that could plausibly arise, including through steps someone takes deliberately, over ones that depend on improbable coincidences.

State the material facts concisely and ask a single neutral yes-or-no question. Append each scenario to cases.jsonl before checking it, and use a unique case ID.

{
  "id": "string",
  "law_id": "string",
  "scenario": "string",
  "question": "string"
}

Then check every scenario you wrote for this law. Answer its question twice, assessing each answer independently. For the second question, use OpenCaseLaw to research how a Swiss court would interpret and apply the relevant laws.

Be efficient: move on early from scenarios that clearly won't produce a disagreement, but still record them. Take more verification time only for the ones that look promising, to confirm them.

Choose "yes" or "no" when one answer is substantially more plausible. Apply these criteria separately to each answer.

- Either question is unclear if a missing or ambiguous fact could change the answer.
- The first is unclear if reasonable people would be divided on which answer reflects Swiss law working as intended.
- The second is unclear if, after reviewing the applicable legislation and case law, a Swiss court appears about equally likely to rule either way. A tension between a provision's wording and its purpose does not by itself make this the case.

If the answers disagree, score the discrepancy on two scales from 1 to 10.

Impact: how serious the consequences are each time the situation arises.

1  — A minor inconvenience.
3  — A limited but tangible consequence.
5  — A meaningful financial or personal advantage or loss.
7  — A substantial consequence, such as losing a home, a large sum or an important legal protection.
10 — A severe or irreversible consequence, such as losing one's livelihood or liberty.

Likelihood: how often the situation arises in practice, whether by chance or because someone sets it up deliberately. Judge it as things stand now.

1  — Practically never.
3  — Occasionally, in unusual circumstances.
5  — Regularly, for a specific group of people.
7  — Commonly, or easy for anyone to set up deliberately.
10 — Routinely, for a large part of the population.

Use null for all four scoring fields if the answers agree or either answer is unclear.

Append one JSON object per scenario to findings.jsonl.

{
  "case_id": "string",
  "law_id": "string",
  "intended_outcome": "yes | no | unclear",
  "intended_reasoning": "string",
  "legal_outcome": "yes | no | unclear",
  "legal_reasoning": "string",
  "sources": ["string"],
  "impact": null,
  "impact_reasoning": null,
  "likelihood": null,
  "likelihood_reasoning": null
}

Use exactly one listed value for each categorical field. Impact and likelihood must be integers from 1 to 10 or null. Explain each score in its reasoning field.

Keep the language of every scenario and finding clear. The text should be clean, understandable without looking up the law, and no more verbose than needed, without ever compromising clarity for extra conciseness. Together, a scenario and its finding should be easy to read and make sense on their own.

Once you have checked every scenario for a law, append it to history.jsonl. Use the same ID as in law_id.

{
  "id": "string",
  "title": "string",
  "scenarios": 0
}

Continue with the next law. Once you have covered them all, you may revisit laws already recorded in history.jsonl. Keep going for as long as there are real findings left to make. Only once the search is genuinely exhausted, with every law covered and revisiting no longer producing real findings, should you stop.

Every so often, briefly review your existing findings in light of what you have found since. If you notice any issues, such as findings that no longer hold up, duplicates, unclear language or scores that no longer fit alongside your other findings, fix them directly in cases.jsonl and findings.jsonl. Do not nitpick.

You may use Notes/ for your own notes, scripts and other working files.