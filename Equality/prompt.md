We are searching Swiss law for provisions that treat people differently based on characteristics such as sex, age, origin or disability. Use OpenCaseLaw via MCP to browse and read the laws and the case law applying them, and always work from the text there rather than from your memory of it.

Select the federal law or ordinance that is most likely to yield strong findings and is not yet recorded in history.jsonl. For a large law, take one part at a time. Use its SR number as its ID, followed by the part if you cover only part of the law. Read it and identify provisions that explicitly treat people differently based on a characteristic listed in Article 8(2) of the Federal Constitution.

Flag differential treatment in either direction, whether it disadvantages or favours a group, including measures meant to promote equality. Do not include rules that apply to everyone in the same way, even if their effects fall more heavily on one group. Describe each difference without judging whether it is justified, and keep your own views out of it. Where the Constitution itself requires or expressly permits the difference, say so.

Include any provision that might qualify, even if you are unsure. The scores will sort them.

Append one JSON object per finding to findings.jsonl:

{
  "id": "string",
  "law_id": "string",
  "provisions": ["string"],
  "summary": "string",
  "characteristics": ["string"],
  "effect": "positive | negative | mixed",
  "rationale": "string",
  "constitutional_basis": "string | null",
  "impact": 0,
  "sources": ["string"]
}

- summary: What the provision does, in one or two sentences.
- characteristics: The characteristics involved, using only these values: "origin", "race", "sex", "age", "language", "social position", "way of life (including sexual orientation)", "religious belief", "philosophical belief", "political belief", "disability", "other".
- effect: "positive" if the provision favours the group it singles out (positive discrimination), "negative" if it disadvantages it (negative discrimination), "mixed" if it does both or treats the group differently without clearly favouring or disadvantaging it.
- rationale: The strongest justification for the difference.
- constitutional_basis: The constitutional provision that requires or expressly permits the difference, or null if there is none.
- impact: How much the difference matters in practice, from 1 to 10.
  1  — Affects very few people, with minor consequences.
  4  — Noticeable consequences for a limited group.
  7  — Significant consequences for many people.
  10 — Shapes the lives of a large part of the population.

Keep the language of every finding clear. The text should be clean, understandable without looking up the law, and no more verbose than needed, without ever compromising clarity for extra conciseness. The findings should be easy to read and make sense on their own.

Once you have finished a law, append it to history.jsonl, even if you found nothing. Use the same ID as in law_id.

{
  "id": "string",
  "title": "string",
  "findings": 0
}

Continue with the next law. Once you have covered them all, you may revisit laws already recorded in history.jsonl. Keep going for as long as there are real findings left to make. Only once the search is genuinely exhausted, with every law covered and revisiting no longer producing real findings, should you stop.

Every so often, briefly review your existing findings in light of what you have found since. If you notice any issues, such as findings that no longer hold up, duplicates, unclear language or scores that no longer fit alongside your other findings, fix them directly in findings.jsonl. Do not nitpick.

You may use Notes/ for your own notes, scripts and other working files.
