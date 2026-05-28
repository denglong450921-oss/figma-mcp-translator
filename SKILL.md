---
name: "figma-mcp-translator"
description: "Translates Figma frame text to multiple languages (Ukrainian, Arabic, Russian) using figma-mcp-go. Invoke when user wants to translate a Figma design to another language directly via MCP. Trigger words: translation, translate language, Figma translate, translate frame, multilingual translate, change language, text replace, Figma text, bkk translation, figma-mcp-go translate, 翻译Figma, 多语言翻译, 替换文字, Figma文本翻译."
---

# Figma MCP Translator

Translates text nodes in a Figma frame to a target language using [figma-mcp-go](https://github.com/vkhanhqui/figma-mcp-go). No REST API needed — uses a plugin bridge running inside Figma Desktop.

## Architecture

```
figma-mcp-translator/
├── SKILL.md                    # This file — usage instructions
├── languages/                  # Translation dictionaries
│   ├── uk.json                 # Ukrainian
│   ├── ru.json                 # Russian
│   └── ar.json                 # Arabic
└── scripts/
    └── translate.py            # Bundled batch-translation tool
```

## Prerequisites

1. **figma-mcp-go MCP server** configured in IDE's global `mcp.json`:
   ```json
   {
     "figma-mcp-go": {
       "command": "npx",
       "args": ["-y", "@vkhanhqui/figma-mcp-go"]
     }
   }
   ```
2. **Figma plugin installed** — download `plugin.zip` from [releases](https://github.com/vkhanhqui/figma-mcp-go/releases), import in Figma Desktop via Plugins → Development → Import plugin from manifest.
3. **Plugin running** — Open the target Figma file in Figma Desktop and run the plugin.

## Quick Start

```bash
# Find the frame
echo '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"search_nodes","arguments":{"query":"bkk_russia"}}}' | npx -y @vkhanhqui/figma-mcp-go 2>/dev/null

# Run bundled translator (Russian)
python3 /Users/f/.trae/skills/figma-mcp-translator/scripts/translate.py \
  --frame-id 590:4 --lang ru

# Run bundled translator (Ukrainian)
python3 /Users/f/.trae/skills/figma-mcp-translator/scripts/translate.py \
  --frame-id 585:2 --lang uk
```

## Workflow (Manual)

### Step 1: Find the target frame

Search by frame name:
```bash
echo '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"search_nodes","arguments":{"query":"bkk_UK"}}}' | npx -y @vkhanhqui/figma-mcp-go 2>/dev/null
```

The response includes the frame `id`, `name`, `type`, and dimensions (`width x height`).

> 🔴 **CHECKPOINT**: Verify the returned frame ID matches the target frame. Wrong frame ID → empty or wrong translation results. If the ID is wrong, refine the search query and retry Step 1.

### Step 2: Scan all text nodes

```bash
echo '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"scan_text_nodes","arguments":{"nodeId":"<FRAME_ID>"}}}' | npx -y @vkhanhqui/figma-mcp-go 2>/dev/null
```

This returns every text node with its:
- `id` — used as the target for `set_text`
- `name` — Figma layer name (matched against `shortTexts`)
- `characters` — the actual displayed text (prefix-matched against `longTexts`)

> 🔴 **CHECKPOINT**: Scan the output for any unexpected English-only nodes. If you spot text that should be translated but is missing from the dictionaries, add entries to the JSON language file before proceeding. Running the script without complete dictionaries will leave those nodes untranslated.

### Step 3: Batch translate

Use the bundled script (supports all 3 languages):
```bash
python3 /Users/f/.trae/skills/figma-mcp-translator/scripts/translate.py --frame-id <FRAME_ID> --lang ru
```

The script automates:
1. Scanning all text nodes in the frame
2. Matching each node to a translation (by NAME for short texts, by prefix match for long texts)
3. Sending all `set_text` JSON-RPC calls through a single pipe
4. Verifying the result

> 🔴 **CHECKPOINT**: Confirm that `--frame-id` and `--lang` are correct before execution. Translating with the wrong language code or frame ID requires a full redo. If the script reports set_text errors, check that the figma-mcp-go plugin is running in Figma Desktop.

### Step 4: Verify

The script auto-verifies after translation. If you ran without the script, verify manually:
```bash
echo '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"scan_text_nodes","arguments":{"nodeId":"<FRAME_ID>"}}}' | npx -y @vkhanhqui/figma-mcp-go 2>/dev/null | python3 -c "
import sys, json
data = json.load(sys.stdin)
text = json.loads(data['result']['content'][0]['text'])
eng = 0
for n in text['textNodes']:
    chars = n.get('characters','').strip()
    if not chars or all(c.isdigit() or c in ' .-%/\n\r' for c in chars):
        continue
    has_eng = any(c.isalpha() and c.isascii() for c in chars)
    has_target = any(ord(c) > 1024 for c in chars)
    if has_eng and not has_target:
        eng += 1
        print(f'  ENGLISH: {n[\"name\"][:60]} | {chars[:80].replace(chr(10),\"|\")}')
print(f'\\nEnglish nodes remaining: {eng}')
"
```

> 🔴 **CHECKPOINT**: If English nodes remain, check whether they are:
> - Numerical values (prices, percentages) → intentionally skipped, no action needed
> - Missing dictionary entries → add to the JSON language file, then re-run Step 3
> - Nodes that Figma truncated differently → adjust the `match` prefix in the JSON file

## Matching Algorithm

The translator uses a two-tier matching strategy:

### Short Texts (`shortTexts` in JSON)
- **Match by**: `node.name` (Figma layer name, exact match)
- **Used for**: Section headers, table headers, store types, position titles, team size values
- **Example**: If a Figma layer is named `"Commission ratio"`, it must match the key exactly.

### Long Texts (`longTexts` in JSON)
- **Match by**: `node.characters` starts with the `match` string
- **Used for**: Paragraphs, multi-line descriptions, notes
- **Why prefix?** Figma sometimes truncates long text in the API response, but the beginning of the text is consistent.
- **Example**: A node with characters starting with `"People who register through your invitation link..."` matches the corresponding entry.

### Skipped Nodes
- Purely numerical values (prices: `"300 USD"`, percentages: `"5%"`)
- Nodes containing only whitespace or currency codes

## Language Files

Translation dictionaries are stored as standalone JSON files:

| File | Language | Code |
|------|----------|------|
| [languages/uk.json](file:///Users/f/.trae/skills/figma-mcp-translator/languages/uk.json) | Ukrainian | `uk` |
| [languages/ru.json](file:///Users/f/.trae/skills/figma-mcp-translator/languages/ru.json) | Russian | `ru` |
| [languages/ar.json](file:///Users/f/.trae/skills/figma-mcp-translator/languages/ar.json) | Arabic | `ar` |

Each file has the structure:
```json
{
  "language": "Russian",
  "code": "ru",
  "label": "Русский",
  "shortTexts": { ... },
  "longTexts": [ { "match": "...", "replace": "..." }, ... ]
}
```

## How to Add a New Language

1. **Create the JSON file**: `languages/zh.json`
2. **Copy structure** from `languages/ru.json`
3. **Translate all values** in `shortTexts` and `longTexts` (leave `match` strings in English)
4. **Run**:
   ```bash
   python3 /Users/f/.trae/skills/figma-mcp-translator/scripts/translate.py \
     --frame-id <FRAME_ID> --lang zh
   ```

## ❌ Common Mistakes — What NOT to Do

| # | Anti-Pattern | Why It Fails | Correct Approach |
|---|-------------|-------------|------------------|
| 1 | **Edit JSON language files while translation is running** | Changes won't be picked up mid-session; may cause file corruption | Edit JSON first, save, then run `translate.py` |
| 2 | **Reuse `--frame-id` from a different Figma file** | Frame IDs are file-specific; wrong ID → `set_text` targets random nodes | Always run `search_nodes` to get the current frame ID for the intended file |
| 3 | **Translate all nodes blindly without reviewing scan output** | Some nodes may be placeholders, system UI, or non-translatable labels | Review the scan output first; skip nodes that should stay in English |
| 4 | **Mix multiple languages in one `translate.py` run** | The script handles one language per invocation; overwrites previous translation | Run the script once per language in separate sessions |
| 5 | **Add partial translations to JSON (only some keys filled)** | Untranslated keys will silently fall through, leaving those nodes in English | Complete all translations in the JSON before running the script |
| 6 | **Expect figma-mcp-go to work without the Figma plugin running** | `set_text` requires the plugin bridge; only `scan` works without it | Verify the plugin is running in Figma Desktop before translating |

## Troubleshooting — Fallback Reference

| Trigger Condition | First-Aid Fix | Fallback If Still Fails |
|------------------|---------------|------------------------|
| `search_nodes` returns empty or "No result" | Verify Figma plugin is running: Figma Desktop → Plugins → figma-mcp-go → Run | Restart the plugin; if still empty, check that you are in the correct Figma file |
| `scan_text_nodes` returns fewer nodes than expected | Some text may be in nested frames. Run `scan_text_nodes` on the parent frame instead | Use `search_nodes` with a broader query to locate text-bearing sub-frames |
| Some nodes remain in English after translation | Check if layer NAME matches a `shortTexts` key; check if characters start with a `longTexts` prefix | Run `scan_text_nodes` to compare actual NAME/characters against the JSON file, then add missing entries |
| `set_text` returns an error | Font may not be loaded. Retry the command — figma-mcp-go auto-loads fonts on retry | If retry fails, open Figma Desktop and manually select the target text layer, then re-run the plugin |
| `set_text` succeeds but Figma shows old text | Figma may be caching the display. Close and reopen the Figma file | Select a different frame in Figma, then switch back to force a re-render |
| Rate limiting errors | Not applicable — figma-mcp-go uses a plugin bridge, not the REST API. No rate limits exist | If you see rate limit errors, verify you are using figma-mcp-go and not the Figma REST API |

## Important Notes

- figma-mcp-go MUST be running in Figma Desktop (plugin bridge mode)
- The MCP server communicates via stdin/stdout; batch multiple requests through a single pipe
- Numerical data (prices, percentages, ratios) is automatically skipped
- Salary values like `"300 USD"` are not translated (numbers + currency code stay as-is)
- Translation script uses `npx -y @vkhanhqui/figma-mcp-go` — first run may be slow (downloading package)
