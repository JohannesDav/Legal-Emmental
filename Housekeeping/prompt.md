We are searching Swiss law for provisions that are obsolete or no longer serve a purpose worth keeping them for. These are candidates for repeal or modernisation. Your findings will be ranked by their scores. Use OpenCaseLaw via MCP to browse and read the laws and the case law applying them, and always work from the text there rather than from your memory of it.

Select the federal law or ordinance that is most likely to yield strong findings and is not yet recorded in history.jsonl. For a large law, take one part at a time. Use its SR number as its ID, followed by the part if you cover only part of the law. Read it and identify provisions that should be repealed, merged or updated, for example because the problem they addressed has disappeared, they refer to institutions, technologies or practices that no longer exist, other rules have superseded them, or nobody applies them anymore. OpenCaseLaw's case law can show whether courts still apply a provision.

Judge whether a provision's purpose still exists and whether the provision still serves it, not whether you agree with the policy behind it. A good finding is one that people across the political spectrum would accept as housekeeping.

Include any provision that might qualify, even if you are unsure. The scores will sort them.

Append one JSON object per finding to findings.jsonl:

{
  "id": "string",
  "law_id": "string",
  "provisions": ["string"],
  "summary": "string",
  "purpose": "string",
  "problem": "string",
  "rationale": "string",
  "agreement": 0,
  "impact": 0,
  "fixes": ["string"],
  "sources": ["string"]
}

- summary: What the provision does, in one or two sentences.
- purpose: What the provision was meant to achieve.
- problem: Why it is obsolete or no longer serves that purpose.
- rationale: The strongest case for keeping it as it is.
- agreement: The percentage of Swiss legal professionals, such as practitioners, judges and legal scholars, from 0 to 100, you expect would agree that the fix is an improvement, regardless of their political views, the clients or interests they represent, or any personal stake in the provision.
- impact: The practical effect of the fix, from 1 to 10.
  1  — Purely tidying up: no one's situation changes.
  4  — Saves time, money or confusion for a limited group.
  7  — Removes a noticeable burden or risk for many people or businesses.
  10 — Substantially simplifies an entire area of law.
- fixes: Concrete changes, such as repealing, updating or merging the provision, including any consequential amendments.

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
