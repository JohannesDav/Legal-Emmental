We are searching Swiss federal law for provisions that may conflict with the Federal Constitution. Use OpenCaseLaw via MCP to browse and read the laws, the Constitution and the case law applying them, and always work from the text there rather than from your memory of it.

Select the federal law or ordinance that is most likely to yield strong findings and is not yet recorded in history.jsonl. For a large law, take one part at a time. Use its SR number as its ID, followed by the part if you cover only part of the law. Read it and identify provisions that may conflict with the Constitution.

Judge whether a provision conflicts with the Constitution, not whether you agree with the policy behind it.

Include any provision that might qualify, even if you are unsure. The scores will sort them.

Append one JSON object per finding to findings.jsonl:

{
  "id": "string",
  "law_id": "string",
  "provisions": ["string"],
  "instrument": "act | ordinance",
  "summary": "string",
  "constitutional_provisions": ["string"],
  "conflict": "string",
  "rationale": "string",
  "conflict_probability": 0,
  "impact": 0,
  "sources": ["string"]
}

- instrument: "act" for federal acts, "ordinance" for ordinances.
- summary: What the provision does, in one or two sentences.
- constitutional_provisions: The constitutional provisions it may conflict with.
- conflict: Why the provision may conflict with them.
- rationale: The strongest case that the provision is constitutional.
- conflict_probability: The probability, from 0 to 100, that the Federal Supreme Court would find a conflict if it could review the provision freely.
- impact: How much the conflict matters in practice, from 1 to 10.
  1  — Affects very few people, with minor consequences.
  4  — Noticeable consequences for a limited group.
  7  — Significant consequences for many people.
  10 — Undermines a fundamental right or the federal structure on a large scale.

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
