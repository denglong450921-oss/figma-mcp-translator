#!/usr/bin/env python3
"""
figma-mcp-translator: Batch translate text nodes in a Figma frame using figma-mcp-go.

Usage:
    # English → Russian
    python3 translate.py --frame-id 590:4 --lang ru

    # English → Ukrainian
    python3 translate.py --frame-id 585:2 --lang uk

    # English → Arabic
    python3 translate.py --frame-id <FRAME_ID> --lang ar
"""
import json
import subprocess
import sys
import argparse
import os

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANG_DIR = os.path.join(SKILL_DIR, "languages")

def load_language(lang_code):
    path = os.path.join(LANG_DIR, f"{lang_code}.json")
    if not os.path.exists(path):
        print(f"Error: Language file not found: {path}")
        print(f"Available: {list_available_languages()}")
        sys.exit(1)
    with open(path) as f:
        return json.load(f)

def list_available_languages():
    langs = []
    for f in os.listdir(LANG_DIR):
        if f.endswith(".json"):
            with open(os.path.join(LANG_DIR, f)) as fh:
                data = json.load(fh)
                langs.append(f"{data['code']} ({data['language']})")
    return ", ".join(langs)

def call_figma(data):
    """Send JSON-RPC to figma-mcp-go and return response"""
    proc = subprocess.run(
        ["npx", "-y", "@vkhanhqui/figma-mcp-go"],
        input=data if isinstance(data, str) else json.dumps(data),
        capture_output=True, text=True, timeout=120
    )
    return proc

def scan_text_nodes(frame_id):
    """Step 1: Scan all text nodes in the frame"""
    req = json.dumps({
        "jsonrpc": "2.0", "id": 1,
        "method": "tools/call",
        "params": {"name": "scan_text_nodes", "arguments": {"nodeId": frame_id}}
    })
    proc = call_figma(req)
    result = json.loads(proc.stdout)
    text_data = json.loads(result["result"]["content"][0]["text"])
    return text_data["textNodes"]

def match_and_translate(nodes, lang_data):
    """Step 2: Match nodes to translations"""
    short = lang_data["shortTexts"]
    long_entries = lang_data["longTexts"]
    commands = []

    for n in nodes:
        nid = n["id"]
        chars = n.get("characters", "").strip()
        name = n.get("name", "")
        if not chars:
            continue
        # Skip purely numerical data
        if all(c.isdigit() or c in " .-%/\n\r" for c in chars):
            continue
        if chars in ("USD",):
            continue

        matched = False
        # Long text matching (by characters prefix)
        for entry in long_entries:
            if chars.startswith(entry["match"]):
                if chars != entry["replace"]:
                    commands.append({"nodeId": nid, "text": entry["replace"]})
                matched = True
                break
        if matched:
            continue

        # Short text matching (by NAME)
        if name in short:
            ru = short[name]
            if chars != ru:
                commands.append({"nodeId": nid, "text": ru})
            continue

    return commands

def batch_set_text(commands):
    """Step 3: Send all set_text commands through a single pipe"""
    if not commands:
        print("  Nothing to translate — all nodes already up to date.")
        return 0, 0

    requests = []
    for i, cmd in enumerate(commands):
        requests.append(json.dumps({
            "jsonrpc": "2.0", "id": i + 1,
            "method": "tools/call",
            "params": {"name": "set_text", "arguments": cmd}
        }))

    input_data = "\n".join(requests)
    proc = call_figma(input_data)

    success = 0
    fail = 0
    for line in proc.stdout.strip().split("\n"):
        if not line.strip():
            continue
        try:
            resp = json.loads(line)
            if "result" in resp:
                success += 1
            elif "error" in resp:
                print(f"  FAIL: {resp.get('error', {}).get('message', resp['error'])}")
                fail += 1
        except json.JSONDecodeError:
            pass

    return success, fail

def verify_translation(frame_id, lang_code):
    """Step 4: Verify translation by re-scanning"""
    nodes = scan_text_nodes(frame_id)
    eng_count = 0
    for n in nodes:
        chars = n.get("characters", "").strip()
        if not chars or all(c.isdigit() or c in " .-%/\n\r" for c in chars):
            continue
        has_eng = any(c.isalpha() and c.isascii() for c in chars)
        has_target = any(ord(c) > 1024 for c in chars)
        if has_eng and not has_target:
            eng_count += 1
            name = n.get("name", "")[:60]
            c_short = chars[:80].replace("\n", "|")
            print(f"  REMAINING: {name} → {c_short}")

    return eng_count

def main():
    parser = argparse.ArgumentParser(description="Translate Figma frame text using figma-mcp-go")
    parser.add_argument("--frame-id", required=True, help="Figma frame node ID (e.g. 590:4)")
    parser.add_argument("--lang", required=True, help="Target language code (ru, uk, ar)")
    parser.add_argument("--verify", action="store_true", default=True, help="Verify after translation")
    args = parser.parse_args()

    print(f"Loading {args.lang} language...")
    lang_data = load_language(args.lang)
    print(f"  {lang_data['language']} ({lang_data['code']})")

    print(f"\nStep 1: Scanning frame {args.frame_id}...")
    nodes = scan_text_nodes(args.frame_id)
    print(f"  Found {len(nodes)} text nodes")

    print(f"\nStep 2: Matching translations...")
    commands = match_and_translate(nodes, lang_data)
    print(f"  Nodes to translate: {len(commands)}")

    print(f"\nStep 3: Batch translating via figma-mcp-go...")
    success, fail = batch_set_text(commands)
    print(f"  Success: {success}/{len(commands)}, Failed: {fail}")

    if args.verify and success > 0:
        print(f"\nStep 4: Verifying translation...")
        remaining = verify_translation(args.frame_id, args.lang)
        if remaining == 0:
            print(f"\n{'=' * 50}")
            print(f"  ✅ ALL TEXT NODES TRANSLATED TO {lang_data['language'].upper()}!")
            print(f"{'=' * 50}")
        else:
            print(f"\n⚠ {remaining} nodes still have English text (likely numerical values)")

if __name__ == "__main__":
    main()
