We are searching Swiss law for provisions that most voters would reject if they were put to a vote. These are candidates for popular initiatives. Your findings will be ranked by their scores. Use OpenCaseLaw via MCP to browse and read the laws, and always work from the text there rather than from your memory of it.

Select the federal law or ordinance that is most likely to yield strong findings and is not yet recorded in history.jsonl. Look for changes voters might want in any political direction, across different areas of law. A change can remove or loosen a rule as well as add or tighten one. Beyond contested political questions, look for outdated or forgotten provisions that nearly everyone would agree should change once they knew about them. For a large law, take one part at a time. Use its SR number as its ID, followed by the part if you cover only part of the law. Read it and identify provisions that a majority of Swiss voters would want to change or remove.

For each provision, imagine it were put to a vote and voters heard the usual arguments on both sides. Many provisions are little known, so ask how voters would react if they knew about them, not whether anyone is currently complaining. Take into account how Swiss voters have actually voted on comparable proposals, and keep your own views out of it.

Include any provision that a substantial share of voters might want changed, even if a majority seems unlikely. The scores will sort them.

Append one JSON object per finding to findings.jsonl:

{
  "id": "string",
  "law_id": "string",
  "provisions": ["string"],
  "summary": "string",
  "objection": "string",
  "rationale": "string",
  "expected_support": 0,
  "intensity": 0,
  "fixes": ["string"],
  "sources": ["string"]
}

- summary: What the provision does, in one or two sentences.
- objection: Why voters would want to change it.
- rationale: Why the provision exists and the strongest case for keeping it.
- expected_support: The percentage of voters, from 0 to 100, you expect would vote to change or remove the provision.
- intensity: How strongly voters would care, from 1 to 10.
  1  — Hardly anyone would notice the change.
  4  — Those affected would care, but it would attract little public attention.
  7  — It would spark broad public debate.
  10 — It would dominate a national campaign.
- fixes: What voters would want instead, as concrete proposals.

For expected_support, ignore turnout: assume every eligible voter is asked.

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