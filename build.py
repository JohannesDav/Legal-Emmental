"""Run python3 build.py to refresh the results page and README usage estimates."""
import hashlib
import json
import os
import re
import unicodedata
from html import escape
from pathlib import Path
from urllib.parse import quote

import codex_usage

# Vector trace of Swiss cheese book icon.png. Keep the builder self-contained.
LOGO = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="78 48 457 548">
  <path fill="#182e37" fill-rule="evenodd" d="
    M161 50 H503 Q532 50 532 81 V161
    A74 74.5 0 0 0 532 310 V466 Q532 481 520 489
    L521 557 C530 578 517 593 494 593 H151
    C109 593 80 561 80 518 V137 C80 90 116 50 161 50 Z
    M185 175 a68.5 70.5 0 1 0 137 0 a68.5 70.5 0 1 0 -137 0 Z
    M349 362 a52 53 0 1 0 104 0 a52 53 0 1 0 -104 0 Z
    M190 381 a26 27 0 1 0 52 0 a26 27 0 1 0 -52 0 Z
    M154 489 H497 V559 H154 A35 35 0 0 1 154 489 Z"/>
</svg>"""

# A square, pixel-aligned version for browser tabs, independent of the page theme.
FAVICON = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16">
  <style>
    .cover{fill:#405e75}.paper{fill:#ffffff}
    @media(prefers-color-scheme:dark){.cover{fill:#b3c7d8}.paper{fill:#191919}}
  </style>
  <path class="cover" d="M3 0H15V4a2.25 2.25 0 0 0 0 4.5V13h-1v2h1v1H3a2 2 0 0 1-2-2V2a2 2 0 0 1 2-2Z"/>
  <g class="paper">
    <circle cx="5.5" cy="3.5" r="2"/>
    <circle cx="10" cy="9" r="1.6"/>
    <circle cx="5" cy="10" r="1"/>
    <path d="M3.5 13H13v2H3.5a1 1 0 0 1 0-2Z"/>
  </g>
</svg>"""

ROOT = Path(__file__).resolve().parent


def rows(agent, file="findings"):
    path = ROOT / agent / (file + ".jsonl")
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as exc:
                if not line.endswith("\n"):
                    print(f"Skipping unfinished last line in {path}")
                    break
                raise ValueError(f"{path}:{number}: {exc}") from exc


def findings(agent):
    results = list(rows(agent))
    if agent != "Fuzzer":
        return results
    # Only a definite disagreement is a finding. Attach its question and facts.
    cases = {case["id"]: case for case in rows(agent, "cases")}
    final = []
    for row in results:
        if {row["intended_outcome"], row["legal_outcome"]} == {"yes", "no"}:
            if any(row.get(key) is None for key in ("impact", "likelihood")):
                raise ValueError(f"Fuzzer case {row['case_id']} needs both impact and likelihood. "
                                 "Rebuild after rescoring finishes.")
            case = cases[row["case_id"]]
            final.append(dict(row, question=case["question"], scenario=case["scenario"]))
    return final


def characteristic_options(prompt, results):
    field = re.search(r"(?ms)^- characteristics:(.*?)(?=^- |\Z)", prompt)
    allowed = re.findall(r'"([^"]+)"', field[1]) if field else []
    if not allowed:
        raise ValueError("Cannot read allowed characteristics from Equality/prompt.md")
    present = {tag for row in results for tag in row["characteristics"]}
    return [tag for tag in allowed if tag in present]


PAGE_SIZE = 20
CHUNK_SIZE = 100
SEARCH_SIZE = 20 * CHUNK_SIZE
FIELDS = {
    "Fuzzer": ["impact", "likelihood", "legal_outcome"],
    "Housekeeping": ["impact", "agreement"],
    "Opinion": ["expected_support", "intensity"],
    "Equality": ["impact", "effect", "characteristics"],
    "Constitution": ["conflict_probability", "impact", "instrument"],
}


def default_rank(name, row):
    if name == "Equality":
        # Negative findings come first so the default filter needs no index.
        return row["effect"] == "negative", row["impact"]
    first, second = FIELDS[name][:2]
    return row[first] * row[second], row["impact"] if name == "Fuzzer" else 0


def search_index(results):
    # Search matches substrings within whitespace-separated terms, including
    # citations and URLs. Store each word once, with gaps between its row numbers.
    words = {}
    for i, row in enumerate(results):
        values = (item for value in row.values()
                  for item in (value if isinstance(value, list) else [value]))
        text = " ".join(str(item) for item in values if item is not None)
        text = "".join(c for c in unicodedata.normalize("NFD", text)
                       if not unicodedata.category(c).startswith("M")).lower()
        for word in set(text.split()):
            words.setdefault(word, []).append(i)
    index = []
    for word, positions in sorted(words.items()):
        gaps = [i - j for i, j in zip(positions, [0] + positions)]
        index.append([word, *gaps])
    return index


def result_files(directory, name, results, files):
    def store(filename, values):
        content = (encode(values) + "\n").encode("utf-8")
        files[directory / filename] = content
        return hashlib.sha256(content).hexdigest()[:12]

    # Store details in browsing order, but retain input order in the index
    # for "Latest added" and stable ties under every other sort.
    order = sorted(range(len(results)), key=lambda i: default_rank(name, results[i]), reverse=True)
    ranked = [results[i] for i in order]
    index = [None] * len(results)
    for position, i in enumerate(order):
        row = results[i]
        index[i] = [position, row["law_id"], *(row[k] for k in FIELDS[name])]
    chunks = [store(f"{i // CHUNK_SIZE}.json", ranked[i:i + CHUNK_SIZE])
              for i in range(0, len(ranked), CHUNK_SIZE)]
    searches = [store(f"search-{i // SEARCH_SIZE}.json", search_index(ranked[i:i + SEARCH_SIZE]))
                for i in range(0, len(ranked), SEARCH_SIZE)]
    return chunks, searches, store("index.json", index), ranked[:PAGE_SIZE]


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def token_label(count):
    if count >= 1_000_000_000:
        return f"{count / 1e9:.2f}B"
    if count >= 1_000_000:
        return f"{count / 1e6:.0f}M"
    return f"{count:,}"


def usage_blocks(readme):
    """Locate only the managed values, regardless of surrounding prose or order."""
    blocks = {}
    for key in ("hours", "tokens", "table", "breakdown"):
        start, end = f"<!-- usage:{key} -->", f"<!-- /usage:{key} -->"
        if readme.count(start) != 1 or readme.count(end) != 1:
            return None
        left, right = readme.index(start) + len(start), readme.index(end)
        content = readme[left:right].strip()
        if right < left or "<!--" in content:
            return None
        if key in ("table", "breakdown"):
            if any(not line.strip().startswith("|") for line in content.splitlines() if line.strip()):
                return None
        elif not re.fullmatch(r"\d+(?:\.\d+)?", content):
            return None
        blocks[key] = (left, right)
    return blocks


def token_breakdown(usage):
    # GPT-6.3 Astra Standard, USD per million short-context tokens, 2026-12-28.
    # https://developers.openai.com/api/docs/models/gpt-6.3-astra
    cached = usage["cached_input_tokens"]
    reasoning = usage["reasoning_output_tokens"]
    categories = [
        # Estimate all uncached input at the 30-minute cache-write rate.
        ("Cache writes", usage["input_tokens"] - cached, 10),
        ("Cached input", cached, 0.40),
        ("Reasoning", reasoning, 40),
        ("Output excluding reasoning", usage["output_tokens"] - reasoning, 40),
    ]
    table = ["| Token type | Tokens | USD per million | Estimated cost (USD) |",
             "|---|---:|---:|---:|"]
    total = 0
    for label, count, rate in categories:
        cost = count * rate / 1_000_000
        total += cost
        table.append(f"| {label} | {count:,} | ${rate:.2f} | ${cost:,.2f} |")
    table.append(f"| **Total** | **{usage['total_tokens']:,}** | | **${total:,.2f}** |")
    return table


def update_usage(readme, agents):
    """Refresh the summary and both tables together, or preserve all three."""
    blocks = usage_blocks(readme)
    if not blocks:
        print("Keeping README estimates: check the usage markers.")
        return readme
    home = Path(os.environ.get("CODEX_HOME") or "~/.codex").expanduser()
    try:
        totals = codex_usage.collect(home, ROOT)
    except OSError as exc:
        print(f"Keeping README estimates: {exc}")
        return readme
    if not all(totals.get(name, {}).get("total_tokens") for name in agents):
        print("Keeping README estimates: missing agent logs.")
        return readme

    hours = sum(totals[name]["active"] for name in agents) / 3600
    usage = {key: sum(totals[name][key] for name in agents) for key in codex_usage.FIELDS}
    tokens = usage["total_tokens"]
    if (usage["input_tokens"] + usage["output_tokens"] != tokens
            or not 0 <= usage["cached_input_tokens"] <= usage["input_tokens"]
            or not 0 <= usage["reasoning_output_tokens"] <= usage["output_tokens"]):
        print("Keeping README estimates: inconsistent token counts.")
        return readme
    values = {"hours": f"{hours:.0f}", "tokens": f"{tokens / 1e9:.2f}"}
    for key, value in values.items():
        left, right = blocks[key]
        if float(value) < float(readme[left:right]):
            print("Keeping README estimates: lower local totals.")
            return readme

    reviewed = {name: len({r["id"] for r in rows(name, "history")}) for name in agents}
    table = ["| Agent | Laws or parts of laws reviewed | Estimated active hours | Tokens |",
             "|---|---:|---:|---:|"]
    for name in agents:
        row = totals[name]
        table.append(f"| {name} | {reviewed[name]:,} | {row['active'] / 3600:.1f} | {token_label(row['total_tokens'])} |")
    table.append(f"| **Total** | **{sum(reviewed.values()):,}** | **{hours:.1f}** | **{token_label(tokens)}** |")
    newline = "\r\n" if "\r\n" in readme else "\n"
    values["table"] = newline.join(["", "", *table, "", ""])
    values["breakdown"] = newline.join(["", "", *token_breakdown(usage), "", ""])
    # Work backwards so earlier offsets remain valid.
    for key in sorted(blocks, key=blocks.get, reverse=True):
        left, right = blocks[key]
        readme = readme[:left] + values[key] + readme[right:]
    return readme


def build():
    readme_path = ROOT / "README.md"
    readme = readme_path.read_bytes().decode("utf-8")
    sections = re.split(r"(?m)^#{1,6}[ \t]+(.+?)\s*?$", readme)
    md = {title.strip().casefold(): body.strip() for title, body in zip(sections[1::2], sections[2::2])}
    agents = {}
    files = {}
    data_dir = ROOT / "data"
    data_dir.mkdir(exist_ok=True)
    obsolete = set()
    for name, fields in FIELDS.items():
        results = findings(name)
        prompt = (ROOT / name / "prompt.md").read_text(encoding="utf-8")
        directory = data_dir / name.lower()
        directory.mkdir(exist_ok=True)
        chunks, searches, version, first_page = result_files(directory, name, results, files)
        obsolete.add(data_dir / (name.lower() + ".json"))
        obsolete.update(path for path in directory.glob("*.json") if re.fullmatch(r"(search-)?[0-9]+", path.stem))
        initial = len(results)
        # Small option lists keep the controls usable while the findings load.
        options = {"law": sorted({row["law_id"].split()[0] for row in results})}
        if name == "Equality":
            initial = sum(row["effect"] == "negative" for row in results)
            options["characteristics"] = characteristic_options(prompt, results)
        elif name == "Constitution":
            options["instrument"] = sorted({row["instrument"] for row in results})
        elif name == "Fuzzer":
            options["legal_outcome"] = sorted({row["legal_outcome"] for row in results})
            preview = first_page
        agents[name] = dict(description=md[name.casefold()], prompt=prompt, count=len(results),
                            initial=initial, fields=fields, options=options, chunks=chunks, searches=searches,
                            base=f"data/{directory.name}/", version=version)
        print(f"{name}: {len(results):,}")
    payload = encode(dict(agents=agents, preview=preview, size=PAGE_SIZE, chunkSize=CHUNK_SIZE,
                          searchSize=SEARCH_SIZE)).replace("<", r"\u003c")
    updated = update_usage(readme, agents)
    if updated != readme:
        files[readme_path] = updated.encode("utf-8")
    output = ROOT / "index.html"
    page = HTML.replace("ICON_URL", quote(FAVICON)).replace("HEADER_ICON", LOGO)
    page = page.replace("DISCLAIMER_TEXT", escape(md["disclaimer"], quote=False))
    files[output] = page.replace("DATA_JSON", payload).encode("utf-8")
    # Publish the index last, replacing the old page only after all data is ready.
    for path, content in files.items():
        temp = path.with_suffix(path.suffix + ".tmp")
        temp.write_bytes(content)
        temp.replace(path)
    for path in obsolete.difference(files):
        if path.is_file():
            path.unlink()
    print(output)


HTML = r"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Legal Emmental</title>
<meta name="description" content="AI agents looking for holes in Swiss law. Explore potential loopholes, outdated rules, unequal treatment and possible constitutional conflicts.">
<script>
// Apply a saved preference before the first paint. Storage may be blocked for local files.
const themeKey='legal-emmental-theme';
const root=document.documentElement;
try{
  if(localStorage.getItem(themeKey)==='light')root.dataset.theme='light';
}catch{}
</script>
<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,ICON_URL">
<style>
*{box-sizing:border-box}
:root:not([data-theme="light"]){
  color-scheme:dark;
  --paper:#171717;--surface:#232323;--expanded:#292929;--chip:#323232;
  --ink:#f0f0ef;--gray:#b6b6b6;--intro:#c9c9c9;--body:#ddd;
  --primary:#b3c7d8;--reference:#b3cde2;--accent:#8ea4b6;--soft:#31383e;--focus:#b6cadf;
  --line:#393939;--border:#505050;--hover:#878787;--track:#414141;
  --field:#212121;--overlay:#0c0d0dc2;
  --rail:#2d2d2d;--selected:#c6d1d9;--selected-ink:#222b32;
}
:root[data-theme="light"]{
  color-scheme:light;
  --paper:#f9f9f9;--surface:#fff;--expanded:#f7f7f7;--chip:#efefef;
  --ink:#212326;--gray:#5c6165;--intro:#45484b;--body:#333639;
  --primary:#405e75;--reference:#385b78;--accent:#657e91;--soft:#e3eaef;--focus:#405e75;
  --line:#e2e2e2;--border:#d3d3d3;--hover:#919191;--track:#e7e7e7;
  --field:#fff;--overlay:#181a2066;
  --rail:#ebebeb;--selected:#354654;--selected-ink:#fbfdfd;
}
html{scrollbar-gutter:stable;background:var(--paper)}
.logo path{fill:var(--primary)}
#theme{position:absolute;right:0;justify-content:center;width:40px;height:40px;border-radius:50%;
  border:1px solid var(--line);color:var(--body);flex:none}
#theme:hover{background:var(--soft);color:var(--primary)}
#theme svg{width:20px;height:20px}
[data-theme="light"] .sun,:root:not([data-theme="light"]) .moon{display:none}
:root:not([data-theme="light"]) input::placeholder{color:var(--gray);opacity:1}
body{margin:0;background:var(--paper);color:var(--ink);font:15px/1.5 system-ui,sans-serif}
.wrap{width:min(1100px,91%);margin:auto}
.flex,button,.control,.metrics,.tools{display:flex;align-items:center;gap:10px}
.brand{position:relative;padding:23px 0 6px;font-size:21px;letter-spacing:-.8px;font-weight:710}
.project{display:flex;align-items:baseline;flex-wrap:wrap;gap:4px 16px;margin:0;color:var(--gray)}
.project a{font-size:14px;font-weight:550;text-underline-offset:3px}
.logo{display:flex;width:30px;height:36px}
.logo svg{width:100%;height:100%}
button,input,select{color:inherit;font:inherit;min-width:0}
button,select{cursor:pointer}
button{background:none;border:0;padding:0;font-weight:550}
button:hover,a,summary:hover{color:var(--primary)}
:focus-visible{outline:3px solid var(--focus);outline-offset:2px}
svg.icon{width:18px;height:18px;flex:none;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
nav{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:3px;padding:4px;
  margin-top:20px;background:var(--rail);border-radius:12px}
nav button{display:block;text-align:center;min-height:46px;padding:8px 0;border-radius:9px;
  font-size:16px;font-weight:600;line-height:1.35;letter-spacing:-.22px;color:var(--body);
  -webkit-tap-highlight-color:transparent}
nav span{margin-left:8px;font-size:13px;font-weight:450;letter-spacing:0;color:var(--gray);font-variant-numeric:tabular-nums}
@media(hover:hover){nav button:not([aria-current]):hover{background:var(--paper);color:var(--primary)}}
nav button[aria-current]{background:var(--selected);color:var(--selected-ink)}
nav [aria-current] span{color:inherit}
.hero{padding:28px 0 22px}
h1,h2{font:normal 30px/1.1 Georgia,serif;letter-spacing:-1px;margin:0 0 12px}
#intro{max-width:84ch;color:var(--intro);line-height:1.65;margin:0}
#showPrompt{color:var(--primary);font-size:14px;gap:6px;margin-top:7px;padding:4px 0}
#showPrompt:hover{text-decoration:underline;text-underline-offset:3px}
#showPrompt svg{width:16px}
#promptDialog{width:min(94%,760px);padding:0;max-height:88vh;max-height:88dvh}
#promptDialog .flex{position:sticky;top:0;background:var(--surface);border-bottom:1px solid var(--line);padding:18px 24px;justify-content:space-between}
#promptDialog h2{margin:0;font-size:27px}
#promptText{white-space:pre-wrap;line-height:1.65;margin:0;padding:22px 24px 30px;tab-size:2}
body:has(dialog[open]){overflow:hidden}
.tools{font-size:14px}
.control,.box{border:1px solid var(--border);border-radius:8px;background:var(--field);padding:0 14px;height:44px;gap:9px}
.control{flex:1;min-width:0;color:var(--gray)}
input{width:100%;border:none;background:none;color:var(--ink);height:100%}
input:focus{outline:none}
.control:focus-within{border-color:var(--focus)}
.sort{position:relative;display:flex;align-items:center}
.sort svg{position:absolute;left:14px;pointer-events:none}
.sort select{padding-left:42px}
.box:hover{border-color:var(--hover)}
#toggle[aria-expanded=true]{background:var(--chip)}
#equality{display:flex;align-items:center;gap:16px;margin-top:14px;font-size:14px;flex-wrap:wrap}
#equality>div{min-width:0}
#equality .caption{display:block;font-weight:600;font-size:16px;margin-bottom:6px}
#equality select{width:100%;height:41px;border-color:var(--border)}
#effects{display:flex;background:var(--field);border-radius:8px;border:1px solid var(--line);padding:3px}
#effects button{justify-content:center;padding:6px 12px;border-radius:5px;color:var(--gray)}
#effects [aria-pressed=true]{background:var(--soft);color:var(--primary)}
#filters{display:flex;flex-wrap:wrap;gap:14px;padding:16px 0 4px}
#filters label{font-weight:550;display:grid;gap:5px;font-size:13px;max-width:100%}
#filters select{height:39px;font-weight:400;font-size:14px}
[hidden]{display:none!important}
.bar{justify-content:space-between;font-size:13px;color:var(--gray);margin:18px 0 12px}
#clear{color:var(--primary)}
#list{background:var(--surface);border:1px solid var(--line);border-radius:12px}
details+details{border-top:1px solid var(--line)}
summary{display:flex;align-items:center;gap:28px;padding:22px 25px;list-style:none;cursor:pointer;border-radius:10px}
summary::-webkit-details-marker{display:none}
summary:hover,details[open] summary{background:var(--expanded)}
.copy{flex:1;min-width:0}
.ref{font-size:13px;font-weight:620;color:var(--reference);margin-bottom:6px}
.text,.question{line-height:1.55;color:var(--ink)}
.secondary{margin-top:7px}
.secondary strong{font-weight:630;color:var(--ink);margin-right:5px}
.question{font-weight:620;margin:10px 0}
.answers{display:flex;flex-wrap:wrap;gap:6px 24px;color:var(--gray);font-size:14px}
.answers strong{color:var(--ink);margin-left:6px}
.metrics{gap:20px;text-align:right;color:var(--gray)}
.metric{min-width:74px}
button.metric{display:block;text-align:inherit;font-weight:inherit;cursor:help}
.metric-label{text-decoration:underline dotted var(--hover);text-underline-offset:3px}
.metric:hover .metric-label,.metric:focus-visible .metric-label{text-decoration-color:currentColor}
#metric-tip{position:fixed;z-index:2;width:min(255px,calc(100% - 24px));padding:10px 13px;
  background:var(--surface);color:var(--body);border:1px solid var(--border);border-radius:9px;
  box-shadow:0 3px 14px #0002;font-size:14px;pointer-events:none}
.metric b{font-weight:610;font-size:17px;color:var(--ink);display:block;font-variant-numeric:tabular-nums}
.metric small{color:var(--gray);font-size:13px;font-weight:400}
.meter{display:block;margin-top:5px;background:var(--track);height:4px;border-radius:4px}
.meter i{display:block;background:var(--accent);height:100%;border-radius:inherit}
.arrow{color:var(--gray)}
[open] .arrow{transform:rotate(180deg)}
.detail{padding:2px 25px 23px;background:var(--expanded);border-radius:0 0 12px 12px}
dl{margin:0;border-top:1px solid var(--line);padding-top:3px}
dt{margin:15px 0 3px;font-weight:650;font-size:14px}
dd{margin:0;color:var(--body);max-width:82ch;line-height:1.65}
dd+dd{margin-top:5px}
dd a{text-underline-offset:3px;text-decoration-thickness:1px}
details,dialog{overflow-wrap:anywhere}
#pages{justify-content:center;gap:22px;margin:20px 0;font-size:14px}
:disabled{opacity:.4;cursor:default}
footer{padding:25px 0 38px;color:var(--gray);font-size:15px}
dialog{background:var(--surface);width:min(92%,480px);padding:28px;border:0;border-radius:14px;color:inherit}
dialog::backdrop{background:var(--overlay)}
dialog button{float:right;padding:6px}
h2{font-size:32px;letter-spacing:-.7px}
.empty{text-align:center;padding:42px 10px;color:var(--gray)}
@media(max-width:990px){
nav button{font-size:15px}
nav span{display:block;margin:2px 0 0}
}
@media(max-width:850px){
summary{gap:15px;padding:18px}
.metrics{gap:10px}
.detail{padding:0 18px 20px}
}
@media(max-width:720px){
nav{grid-template-columns:repeat(6,minmax(0,1fr));margin-top:16px}
nav button{grid-column:span 2;min-height:51px;padding:6px 0;font-size:clamp(12px,3.65vw,16px);letter-spacing:-.3px}
nav button:nth-child(n+4){grid-column:span 3}
nav span{font-size:12px}
#equality{gap:12px}
#equality>div{width:100%}
#effects button{flex:auto;font-size:13px;padding:9px 3px}
input{font-size:16px}
.brand{padding-top:14px;font-size:18px}
.project{font-size:14px}
.logo{width:25px;height:30px}
.hero{padding:22px 0 18px}
h1{font-size:21px;letter-spacing:-.6px}
#promptDialog .flex{padding:12px 16px}
#promptText{padding:16px;font-size:14px}
#promptDialog h2{font-size:23px}
#intro{max-width:none;font-size:14px;line-height:1.5}
.tools{flex-wrap:wrap;gap:8px}
.control{flex-basis:100%}
.sort{flex:1;min-width:0}
.sort select{appearance:none;width:100%;padding:0 34px 0 12px}
.sort::after{content:"";position:absolute;right:15px;top:50%;width:7px;height:7px;
  border-right:1.6px solid currentColor;border-bottom:1.6px solid currentColor;
  transform:translateY(-70%) rotate(45deg);pointer-events:none}
.sort svg{display:none}
.box{padding:0 10px}
summary{display:grid;grid-template-columns:1fr auto;gap:13px;padding:16px}
.copy{grid-column:1/-1}
.metrics{gap:24px;text-align:left}
.metric b{font-size:16px}
.meter{display:none}
#filters label{flex:1 1 145px}
.bar{margin:14px 0 9px}
#pages{gap:10px;font-size:13px}
}
@media(max-width:380px){.metrics{flex-wrap:wrap;gap:5px 12px}.tools{font-size:13px}}
@media(max-width:370px){#toggle svg{display:none}}
@media(max-width:350px){#effects{display:grid;grid-template-columns:1fr 1fr;gap:2px}}
@media(max-width:340px){.sort select{padding-left:8px;padding-right:29px}.sort::after{right:12px}#toggle{padding:0 6px}}
</style>
<header><div class="wrap">
<div class="brand flex"><span class="logo" aria-hidden="true">HEADER_ICON</span>Legal Emmental
<button id="theme" type="button" aria-label="Switch to light mode">
<svg class="icon sun" aria-hidden="true" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5"/></svg>
<svg class="icon moon" aria-hidden="true" viewBox="0 0 24 24"><path d="M21 14A9 9 0 0 1 10 3a9.2 9.2 0 1 0 11 11Z"/></svg>
</button></div>
<p class="project"><span>AI agents looking for holes in Swiss law.</span>
<a href="https://github.com/JohannesDav/Legal-Emmental" target="_blank" rel="noopener noreferrer">View on GitHub</a></p>
<nav aria-label="Agents"></nav>
</div></header>
<main class="wrap">
<section class="hero">
<h1></h1><p id="intro"></p>
<button id="showPrompt" aria-haspopup="dialog">
<svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 2h9l5 5v15H5zM14 2v6h5M9 12h6m-6 4h6"/></svg>View full prompt</button>
</section>
<div class="tools">
<label class="control"><svg class="icon" viewBox="0 0 24 24"><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></svg>
<input type="search" id="search" placeholder="Search findings or laws" aria-label="Search findings or laws"></label>
<button id="toggle" class="box" aria-controls="filters" aria-expanded="false"><svg class="icon" viewBox="0 0 24 24"><path d="M3 7h4m4 0h10M3 17h10m4 0h4"/><circle cx="9" cy="7" r="2"/><circle cx="15" cy="17" r="2"/></svg><span>Filters</span></button>
<div class="sort"><svg class="icon" viewBox="0 0 24 24"><path d="M6 4v16m-3-3 3 3 3-3M11 5h10m-10 5h7m-7 5h4"/></svg><select class="box" id="sort" aria-label="Sort findings"></select></div>
</div>
<div id="equality" hidden>
<div>
<label class="caption" for="characteristic">Treats people differently by</label>
<select class="box" id="characteristic"></select>
</div>
<div>
<span class="caption" id="effectLabel">Discrimination</span>
<div id="effects" role="group" aria-labelledby="effectLabel"></div>
</div>
</div>
<div id="filters" hidden></div>
<div class="flex bar"><span id="count" role="status"></span><button id="clear" hidden>Clear filters</button></div>
<section id="list" aria-label="Findings"></section>
<div class="flex" id="pages"><button class="box" id="prev">Previous</button><span></span><button class="box" id="next">Next</button></div>
<footer><strong>Disclaimer:</strong> DISCLAIMER_TEXT<br>Scores and percentages are only agent estimates.</footer>
</main>
<div id="metric-tip" role="tooltip" hidden></div>
<dialog id="promptDialog" aria-labelledby="promptTitle">
<div class="flex"><h2 id="promptTitle"></h2><button aria-label="Close prompt" autofocus><svg class="icon" viewBox="0 0 24 24"><path d="M5 5l14 14M5 19 19 5"/></svg></button></div>
<div id="promptText"></div>
</dialog>
<script type="application/json" id="data">DATA_JSON</script>
<script>
const $=selector=>document.querySelector(selector);
const themeButton=$('#theme');
function labelThemeButton(){
  const next=root.dataset.theme==='light'?'dark':'light';
  themeButton.title='Switch to '+next+' mode';
  themeButton.setAttribute('aria-label',themeButton.title);
}
labelThemeButton();
themeButton.onclick=()=>{
  root.dataset.theme=root.dataset.theme==='light'?'dark':'light';
  labelThemeButton();
  try{localStorage.setItem(themeKey,root.dataset.theme)}catch{}
};
const {agents,preview,size,chunkSize,searchSize}=JSON.parse($('#data').textContent);
const fmt=n=>n.toLocaleString('en-US');
const cap=s=>s[0].toUpperCase()+s.slice(1);
function el(tag,cls='',text=''){
  const node=document.createElement(tag);
  node.className=cls;
  node.textContent=text;
  return node;
}
const labels={impact:'Impact',likelihood:'Likelihood',intensity:'Intensity',agreement:'Agreement',expected_support:'Support',
 conflict_probability:'Conflict risk',effect:'Discrimination',instrument:'Instrument',characteristics:'Characteristic',
 law:'Law',legal_outcome:'Likely ruling'};
const max={impact:10,likelihood:10,intensity:10,agreement:100,expected_support:100,conflict_probability:100};
const combinations={
  Fuzzer:['impact','likelihood'],
  Housekeeping:['impact','agreement'],
  Opinion:['intensity','expected_support'],
  Constitution:['impact','conflict_probability']
};
function combined(r){
  const [score,weight]=combinations[agent];
  return r[score]*r[weight]/(max[weight]===100?100:1);
}
function formula(){
  const [score,weight]=combinations[agent];
  return labels[score]+' × '+labels[weight].toLowerCase();
}
const notes={
 likelihood:'How often the situation arises in practice.',
 agreement:'Estimated share of Swiss legal professionals who would agree the fix is an improvement.',
 expected_support:'Estimated share of eligible voters who would vote for change.',
 intensity:'How strongly voters would care.',
 conflict_probability:'Estimated probability that the Federal Supreme Court would find a conflict if it could review the provision freely.'
};
const list=$('#list'),search=$('#search'),sort=$('#sort'),filters=$('#filters');
const states={},collator=new Intl.Collator('en',{numeric:true});
let agent,fields,page,matched,revision=0,searchTimer;
const law=r=>r.law_id.split(' ')[0];
// Keep source annotations as plain text and only link HTTP(S) destinations.
function appendLinks(node,text){
  function link(label,url){
    const a=el('a','',label);
    a.href=url;a.target='_blank';a.rel='noopener noreferrer';
    node.append(a);
  }
  if(/^https?:\/\/\S+$/i.test(text))return link(text,text);
  const pattern=/\[([^\]\n]+)\]\((https?:\/\/(?:[^\s()]|\([^\s()]*\))+)\)/gi;
  let start=0;
  for(const match of text.matchAll(pattern)){
    node.append(text.slice(start,match.index));
    link(match[1],match[2]);
    start=match.index+match[0].length;
  }
  node.append(text.slice(start));
}
function expand(r,body){
  const dl=el('dl');
  function add(title,value){
    if(!value || !value.length)return;
    dl.append(el('dt','',title));
    for(const item of [value].flat()){
      const dd=el('dd');
      appendLinks(dd,item);
      dl.append(dd);
    }
  }
  add('Provisions',r.provisions?.join(' · '));
  if(r.question){
    add('Intended outcome · '+cap(r.intended_outcome),r.intended_reasoning);
    add('Likely court decision · '+cap(r.legal_outcome),r.legal_reasoning);
    add('Impact',r.impact_reasoning);
    add('Likelihood',r.likelihood_reasoning);
  }
  add('Purpose',r.purpose);

  add('Objection',r.objection);

  add('Constitutional basis',r.constitutional_basis);
  add('Constitutional provisions',r.constitutional_provisions?.join(' · '));

  add(({Equality:'Justification',Constitution:'Case for constitutionality'})[agent]||'Case for keeping the rule',r.rationale);
  if(agent!=='Opinion')add('Proposed changes',r.fixes);
  add('Sources',r.sources);
  body.append(dl);
}
const impactNotes={
 Fuzzer:'How serious the consequences are each time the situation arises.',
 Constitution:'How much the conflict matters in practice.',
 Equality:'How much the difference in treatment matters in practice.',
 Housekeeping:'How much the proposed fix would change in practice.'
};
const tip=$('#metric-tip');
let tipOwner;
function hideTip(){
  tip.hidden=true;
  tipOwner=null;
}
function metricButton(key){
  const button=el('button','metric');
  const note=key==='impact'?impactNotes[agent]:notes[key];
  button.append(el('span','metric-label',labels[key]));
  button.setAttribute('aria-description',note);
  function show(){
    tipOwner=button;
    tip.textContent=note;
    tip.hidden=false;
    const box=button.getBoundingClientRect();
    const left=box.left+(box.width-tip.offsetWidth)/2;
    tip.style.left=Math.max(12,Math.min(left,root.clientWidth-tip.offsetWidth-12))+'px';
    tip.style.top=(box.top>tip.offsetHeight+8?box.top-tip.offsetHeight-8:box.bottom+8)+'px';
  }
  button.onpointerenter=e=>{if(e.pointerType==='mouse')show()};
  button.onpointerleave=e=>{if(e.pointerType==='mouse'&&tipOwner===button)hideTip()};
  button.onfocus=()=>{if(button.matches(':focus-visible'))show()};
  button.onblur=()=>{if(tipOwner===button)hideTip()};
  button.onclick=e=>{
    e.preventDefault();
    if(tipOwner===button&&e.pointerType==='touch')hideTip();
    else show();
  };
  return button;
}
document.addEventListener('pointerdown',e=>{if(tipOwner&&!tipOwner.contains(e.target))hideTip()});
document.addEventListener('keydown',e=>{if(e.key==='Escape')hideTip()});
window.addEventListener('scroll',hideTip,{passive:true});
window.addEventListener('resize',hideTip);
function finding(r){
  const item=el('details'),head=el('summary'),copy=el('div','copy'),metrics=el('div','metrics');
  copy.append(el('div','ref','SR '+r.law_id+(r.instrument?' · '+cap(r.instrument):'')));
  if(r.characteristics)copy.firstChild.textContent+=' · '+r.characteristics.map(cap).join(', ');
  if(r.question){
    const answers=el('div','answers');
    for(const [label,value] of [['Intended outcome',r.intended_outcome],['Likely court decision',r.legal_outcome]]){
      const answer=el('span','',label);
      answer.append(el('strong','',cap(value)));
      answers.append(answer);
    }
    copy.append(el('div','text',r.scenario),el('div','question',r.question),answers);
  }else copy.append(el('div','text',r.summary));
  function explain(label,text){
    const line=el('div','secondary text');
    line.append(el('strong','',label),text);
    copy.append(line);
  }
  if(agent==='Opinion')for(const fix of r.fixes)explain('Proposed change',fix);
  if(r.problem)explain('Problem',r.problem);
  if(r.conflict)explain('Possible conflict',r.conflict);
  for(const key of fields.slice(0,2)){
    const metric=max[key]?metricButton(key):el('div','metric',labels[key]),value=r[key];
    const score=el('b','',key==='effect'?effectLabels[value]:max[key]?value:cap(value));
    metric.append(score);
    if(max[key]){
      score.append(el('small','',max[key]===10?' / 10':'%'));
      const meter=el('span','meter'),fill=el('i');
      fill.style.width=value/max[key]*100+'%';meter.append(fill);metric.append(meter);
    }
    metrics.append(metric);
  }
  const arrow=el('span','arrow');
  arrow.innerHTML='<svg class="icon" viewBox="0 0 24 24"><path d="m6 9 6 6 6-6"/></svg>';
  head.append(copy,metrics,arrow);
  const body=el('div','detail');
  item.append(head,body);
  item.ontoggle=()=>{if(item.open&&!body.firstChild)expand(r,body)};
  return item;
}
const normalize=s=>s.normalize('NFD').replace(/\p{M}/gu,'').toLowerCase();
const characteristic=$('#characteristic');
let effect;
function setEffect(value){
  effect=value;
  for(const b of $('#effects').children)b.setAttribute('aria-pressed',String(b.value===effect));
}
const effectLabels={'':'Any',negative:'Negative',positive:'Positive',mixed:'Mixed'};
for(const [value,label] of Object.entries(effectLabels)){
  const b=el('button','',label);
  if(value==='mixed')b.title='Both favors and disadvantages the group singled out, or treats it differently without clearly doing either.';
  b.value=value;
  b.onclick=()=>{setEffect(value);update()};
  $('#effects').append(b);
}
setEffect('negative');
characteristic.add(new Option('Any characteristic',''));
for(const value of agents.Equality.options.characteristics){
  characteristic.add(new Option(cap(value),value));
}
characteristic.onchange=()=>update();
// Share pending downloads. Keep recently viewed chunks and release older details.
const pending=new Map(),cache=new Map();
async function load(url,count){
  if(cache.has(url)){
    const rows=cache.get(url);
    cache.delete(url);cache.set(url,rows);
    return rows;
  }
  if(!pending.has(url)){
    const request=fetch(url).then(async response=>{
      if(!response.ok)throw new Error('HTTP '+response.status);
      const rows=await response.json();
      if(!Array.isArray(rows)||(count!==undefined&&rows.length!==count))throw new Error('Unexpected findings file');
      cache.set(url,rows);
      if(cache.size>40)cache.delete(cache.keys().next().value);
      return rows;
    }).finally(()=>pending.delete(url));
    pending.set(url,request);
  }
  return pending.get(url);
}
function chunk(data,n){
  return load(data.base+n+'.json?v='+data.chunks[n],Math.min(chunkSize,data.count-n*chunkSize));
}
async function metadata(data){
  if(!data.rows){
    const rows=await load(data.base+'index.json?v='+data.version,data.count);
    data.rows=rows.map(([position,law_id,...values])=>{
      const row={position,law_id};
      data.fields.forEach((key,i)=>row[key]=values[i]);
      return row;
    });
  }
  return data.rows;
}
// A superseded search stops scheduling work. Already requested chunks remain reusable.
async function fetchGroups(numbers,token,fetchOne,consume){
  const queue=numbers.values();
  async function worker(){
    for(const n of queue){
      if(token!==revision)return;
      const rows=await fetchOne(n);
      if(token===revision)consume(n,rows);
    }
  }
  await Promise.all(Array.from({length:Math.min(6,numbers.length)},worker));
}
async function searchRows(data,rows,terms,token){
  const blocks=[...new Set(rows.map(r=>Math.floor(r.position/searchSize)))];
  // Each row advances at most once per term, even if several words match.
  const hits=new Uint32Array(data.count);
  let done=0;
  const words=n=>load(data.base+'search-'+n+'.json?v='+data.searches[n]);
  await fetchGroups(blocks,token,words,(n,entries)=>{
    for(let t=0;t<terms.length;t++){
      for(const entry of entries){
        if(!entry[0].includes(terms[t]))continue;
        let pos=n*searchSize;
        for(let i=1;i<entry.length;i++){
          pos+=entry[i];
          if(hits[pos]===t)hits[pos]++;
        }
      }
    }
    if(blocks.length>1)$('#count').textContent='Searching… '+(++done)+' / '+blocks.length;
  });
  return rows.filter(r=>hits[r.position]===terms.length);
}
function order(rows){
  const [key,dir]=sort.value.split(':');
  if(key==='latest')rows.reverse();
  else if(key==='combined')rows.sort((a,b)=>
    combined(b)-combined(a) || (agent==='Fuzzer'?b.impact-a.impact:0));
  else rows.sort((a,b)=>{
    if(key==='law')return dir*collator.compare(a.law_id,b.law_id);
    return dir*(a[key]-b[key]);
  });
}
async function render(token,focus=false){
  hideTip();
  const data=agents[agent],count=matched?matched.length:data.initial;
  const pages=Math.ceil(count/size);
  page=Math.min(page,Math.max(0,pages-1));
  const start=page*size;
  const positions=matched?matched.slice(start,start+size).map(r=>r.position):
    Array.from({length:Math.min(size,count-start)},(_,i)=>start+i);
  $('#pages').hidden=true;
  $('#count').textContent=fmt(count)+(count===data.count?'':' of '+fmt(data.count))+(count===1?' finding':' findings');
  if(count&&!matched&&agent==='Fuzzer'&&!page){
    list.replaceChildren(...preview.map(finding));
  }else if(count){
    const numbers=[...new Set(positions.map(i=>Math.floor(i/chunkSize)))];
    const details=new Map();
    const loading=setTimeout(()=>{
      if(token===revision)list.replaceChildren(el('div','empty','Loading findings…'));
    },120);
    try{
      await fetchGroups(numbers,token,n=>chunk(data,n),(n,rows)=>details.set(n,rows));
    }finally{clearTimeout(loading)}
    if(token!==revision)return;
    list.replaceChildren(...positions.map(i=>finding(details.get(Math.floor(i/chunkSize))[i%chunkSize])));
  }else list.replaceChildren(el('div','empty','No matching findings'));
  $('#pages').hidden=pages<2;
  $('#pages span').textContent=(page+1)+' / '+pages;
  $('#prev').disabled=!page;
  $('#next').disabled=page+1>=pages;
  if(focus)$('summary')?.focus({preventScroll:true});
  // Prefetch only when the reader reaches the last page of a default chunk.
  if(!matched&&(start+size)%chunkSize===0&&start+size<count){
    chunk(data,(start+size)/chunkSize).catch(()=>{});
  }
}
function failed(token,error){
  if(token!==revision)return;
  ++revision;
  console.error(error);
  $('#pages').hidden=true;
  $('#count').textContent='';
  const message=el('div','empty',location.protocol==='file:'?
    'Open this page through a web server to load the full results.':'Could not load findings.');
  message.setAttribute('role','alert');
  const retry=el('button','box','Retry');
  retry.style.margin='12px auto 0';
  retry.onclick=()=>update(page);
  message.append(retry);
  list.replaceChildren(message);
}
async function update(target=0){
  clearTimeout(searchTimer);
  const token=++revision,data=agents[agent];
  page=target;
  const terms=normalize(search.value.trim()).split(/\s+/).filter(Boolean);
  const active=[...filters.querySelectorAll('select')].filter(s=>s.value);
  $('#toggle span').textContent='Filters'+(active.length?' ('+active.length+')':'');
  const equality=agent==='Equality';
  $('#clear').hidden=!active.length&&!terms.length&&!(equality&&(effect||characteristic.value));
  $('#pages').hidden=true;
  matched=null;
  try{
    const initial=equality?effect==='negative'&&!characteristic.value&&sort.value==='impact:-1':
      sort.value==='combined';
    if(!initial||active.length||terms.length){
      $('#count').textContent=terms.length?'Searching…':'Loading findings…';
      const rows=await metadata(data);
      if(token!==revision)return;
      let results=rows.filter(r=>{
        if(equality){
          if(effect&&r.effect!==effect)return false;
          if(characteristic.value&&!r.characteristics.includes(characteristic.value))return false;
        }
        for(const {name,value} of active){
          if(name==='law'){if(law(r)!==value)return false}
          else if(max[name]){if(r[name]<Number(value))return false}
          else if(![r[name]].flat().includes(value))return false;
        }
        return true;
      });
      if(terms.length)results=await searchRows(data,results,terms,token);
      if(token!==revision)return;
      order(results);
      matched=results;
    }
    await render(token);
  }catch(error){failed(token,error)}
}
function showFilters(open){
  filters.hidden=!open;
  $('#toggle').setAttribute('aria-expanded',String(open));
}
function selectAgent(name){
  if(agent)states[agent]={query:search.value,order:sort.value,open:!filters.hidden,page,
    values:Object.fromEntries([...filters.querySelectorAll('select')].map(s=>[s.name,s.value]))};
  if(agent!==name)list.replaceChildren();
  agent=name;
  const state=states[name]||{};
  fields=agents[name].fields;
  for(const btn of $('nav').children){
    if(btn.dataset.name===name)btn.setAttribute('aria-current','page');
    else btn.removeAttribute('aria-current');
  }
  $('h1').textContent=name;
  $('#intro').textContent=agents[name].description;
  search.value=state.query||'';
  filters.replaceChildren();sort.replaceChildren();
  $('#equality').hidden=agent!=='Equality';
  if(combinations[agent])sort.add(new Option(formula(),'combined'));
  for(const key of ['law',...fields]){
    if(key==='characteristics'||key==='effect')continue;
    const label=el('label','',(max[key]?'Minimum ':'')+(max[key]?labels[key].toLowerCase():labels[key]));
    const s=el('select','box');s.name=key;s.add(new Option('All',''));
    if(max[key]){
      const step=max[key]===10?1:5;
      for(let n=step;n<=max[key];n+=step)s.add(new Option(n+(step===1?'/10':'%'),n));
      sort.add(new Option('Highest '+labels[key].toLowerCase(),key+':-1'));
      sort.add(new Option('Lowest '+labels[key].toLowerCase(),key+':1'));
    }else{
      const values=agents[name].options[key];
      for(const v of [...values].sort(collator.compare))s.add(new Option(key==='law'?'SR '+v:cap(v),v));
    }
    s.value=state.values?.[key]||'';
    label.append(s);filters.append(label);
  }
  sort.add(new Option('Law number ↑','law:1'));
  sort.add(new Option('Law number ↓','law:-1'));
  sort.add(new Option('Latest added','latest'));
  if(state.order)sort.value=state.order;
  showFilters(!!state.open);update(state.page||0);
}
for(const [name,{count}] of Object.entries(agents)){
  const btn=el('button','',name);
  btn.dataset.name=name;btn.append(el('span','',fmt(count)));
  btn.onclick=()=>selectAgent(name);
  $('nav').append(btn);
}
$('#toggle').onclick=()=>showFilters(filters.hidden);
$('#clear').onclick=()=>{
  if(agent==='Equality'){setEffect('');characteristic.value=''}
  search.value='';
  filters.querySelectorAll('select').forEach(s=>s.value='');
  update();
};
sort.onchange=filters.onchange=()=>update();
search.oninput=()=>{
  clearTimeout(searchTimer);
  ++revision;
  page=0;
  $('#pages').hidden=true;
  if(search.value.trim())searchTimer=setTimeout(()=>update(),200);
  else update();
};
function move(step){
  page+=step;
  $('.tools').scrollIntoView();
  const token=++revision;
  render(token,true).catch(error=>failed(token,error));
}
$('#prev').onclick=()=>move(-1);$('#next').onclick=()=>move(1);
const dialog=$('#promptDialog');
$('#showPrompt').onclick=()=>{
  $('#promptTitle').textContent=agent+' prompt';
  $('#promptText').textContent=agents[agent].prompt;
  dialog.showModal();
  dialog.scrollTop=0;
};
dialog.querySelector('button').onclick=()=>dialog.close();
dialog.setAttribute('closedby','any');
if(!('closedBy' in dialog)){
  // Older browsers send backdrop clicks to the dialog itself, as they do for padding.
  function outside(event){
    const box=dialog.getBoundingClientRect();
    return event.target===dialog && (event.clientX<box.left || event.clientX>box.right ||
      event.clientY<box.top || event.clientY>box.bottom);
  }
  let startedOutside=false;
  dialog.addEventListener('pointerdown',event=>{startedOutside=outside(event)});
  dialog.onclick=event=>{
    if(startedOutside && outside(event))dialog.close();
    startedOutside=false;
  };
}
selectAgent('Fuzzer');
</script>
</html>"""

if __name__ == "__main__":
    build()
