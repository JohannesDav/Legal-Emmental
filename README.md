# Legal Emmental

AI agents looking for holes in Swiss law: loopholes, provisions that have outlived their purpose, rules most people would disagree with if they knew about them, and more.

The goal isn't to make a definitive judgment or to say that any of these should be revoked, but to flag the most important ones for human review. Have a look at [what they've found so far](https://www.johannesdavid.ch/Legal-Emmental/).

Instead of a script that sends each law to a model through the API, we let agents browse Swiss federal law themselves and decide what to read. Subscription tokens are heavily subsidized compared to the API, the models seem to work best in the harnesses they were built for, and the search is more focused. The flip side is that the agents don't give every law the same attention, and the results are more path dependent and less reproducible.

Together, the agents have logged about <!-- usage:hours -->181<!-- /usage:hours --> hours of active work and processed <!-- usage:tokens -->8.71<!-- /usage:tokens --> billion tokens.

Contributions are welcome, whether that's running the agents for longer, adapting them to other jurisdictions, or suggesting new things to look for.

## What they look for

### Fuzzer

Looks for loopholes and unintended consequences. The agent writes many short scenarios, each an attempt to make a law produce an outcome it wasn't meant to. It then answers each scenario twice: what outcome people would expect if the law worked as intended, and what a Swiss court would most likely decide. Scenarios where the two answers clearly differ get flagged.

### Housekeeping

Looks for provisions that are obsolete or no longer serve their purpose, such as rules about things that no longer exist, rules other laws have superseded, or rules nobody applies anymore.

### Opinion

Looks for provisions that most Swiss voters would want changed if they knew about them, and estimates how many would.

### Equality

Looks for provisions that explicitly treat people differently based on characteristics such as sex, age, origin or disability, whether they disadvantage or favor a group.

### Constitution

Looks for provisions that may conflict with the Federal Constitution, and estimates how likely the Federal Supreme Court would be to find a conflict if it could review them.

## Running them

You need an AI agent that supports MCP and can run unattended for a long time. We used GPT-6.3 Astra in Codex CLI, mostly in persistent mode and with a goal set. The agents read laws and case law through the [OpenCaseLaw](https://opencaselaw.ch) MCP server, so add it (`https://mcp.opencaselaw.ch/mcp`), open the folder and give the agent its prompt.

Start one agent in each folder with:

```
/goal Follow the instructions in prompt.md.
```

Results go to JSONL files in each folder. To follow progress, run this in the folder:

```
python3 status.py --watch
```

To rebuild the results page and update the usage estimates from local Codex logs, run this in the repo's root folder:

```
python3 build.py
```

## How long they ran

This table shows how much work each agent has done so far. They've only covered a fraction of Swiss federal law, so there's probably plenty left to find.

<!-- usage:table -->

| Agent | Laws or parts of laws reviewed | Estimated active hours | Tokens |
|---|---:|---:|---:|
| Fuzzer | 112 | 41.2 | 1.84B |
| Housekeeping | 1,233 | 36.3 | 1.83B |
| Opinion | 3,479 | 36.7 | 1.47B |
| Equality | 4,195 | 34.0 | 1.82B |
| Constitution | 1,027 | 33.2 | 1.74B |
| **Total** | **10,046** | **181.4** | **8.71B** |

<!-- /usage:table -->

The tokens break down as follows. The last column shows roughly what they would have cost if we had used [the API](https://developers.openai.com/api/docs/models/gpt-6.3-astra) instead of a subscription.

<!-- usage:breakdown -->

| Token type | Tokens | USD per million | Estimated cost (USD) |
|---|---:|---:|---:|
| Cache writes | 96,573,749 | $10.00 | $965.74 |
| Cached input | 8,592,316,974 | $0.40 | $3,436.93 |
| Reasoning | 1,102,686 | $40.00 | $44.11 |
| Output excluding reasoning | 16,235,002 | $40.00 | $649.40 |
| **Total** | **8,706,228,411** | | **$5,096.17** |

<!-- /usage:breakdown -->

## Thanks

- [OpenCaseLaw](https://opencaselaw.ch) by Jonas Hertner, which provides the infrastructure that makes a project like this possible.
- The idea of searching all of Swiss law for problems came from Manuel Capel's [Swiss law audit](https://mancap314.github.io/swiss-law-audit.html).
- The idea of applying coding practices to law, which led to the *Fuzzer* agent, came from *The Argument Gym: A Test-Driven Pattern for Iterative LLM-Assisted Litigation Drafting* (Quinten Steenhuis, Marc Lauritsen and Hannes Westermann), presented by Quinten Steenhuis at JURIX 2026.
- The idea of searching large bodies of law for discriminatory statutes, which led to the *Equality* agent, came from *Hidden in Plain Text: LLM-Assisted Detection of Discriminatory Local Laws* (Dan Bateyko, Yasmine Mabene, Derek Ouyang and Daniel Ho), presented by Yasmine Mabene at ICAIL 2026.

## Disclaimer

The agents' output has not been reviewed and is not legal advice. Don't act on any of it, least of all to get around or break a law.
The agents have only covered a small part of Swiss law so far, so this is not a complete review and no conclusions should be drawn from a lack of findings.