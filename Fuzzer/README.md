# Fuzzer

A single agent runs from this folder with access to OpenCaseLaw via MCP. Its prompt is in `prompt.md`. Run `python3 status.py --watch` to monitor progress.

| File | Purpose |
|---|---|
| history.jsonl | Every law covered, with the number of scenarios tried |
| cases.jsonl | Every scenario, written before it is checked |
| findings.jsonl | The result of checking each scenario |
