import os
import glob
import json
import subprocess

print("=== CHECKING ALL JS / TS / JSON / TSX FILES ===")

# 1. JSON check
print("\n--- JSON Validation ---")
for p in glob.glob("C:/help_teamp.org/**/*.json", recursive=True):
    if ".agents" in p or "node_modules" in p:
        continue
    try:
        with open(p, "r", encoding="utf-8") as f:
            json.load(f)
        print(f"[OK] JSON: {p}")
    except Exception as e:
        print(f"[FAIL] JSON: {p} -> {e}")

# 2. JS / TS files import check with Node
print("\n--- ESM & TS Check via Node ---")
for p in glob.glob("C:/help_teamp.org/**/*.ts", recursive=True) + glob.glob("C:/help_teamp.org/**/*.js", recursive=True):
    if ".agents" in p or "node_modules" in p:
        continue
    rel = os.path.relpath(p, "C:/help_teamp.org").replace("\\", "/")
    cmd = ["C:/Users/Dev/AppData/Roaming/Antigravity/bin/node.cmd", "--experimental-strip-types", "-e", f'import("./{rel}").catch(e => console.error("RUN_ERR:", e.message))']
    res = subprocess.run(cmd, cwd="C:/help_teamp.org", capture_output=True, text=True)
    if "SyntaxError" in res.stderr:
        print(f"[FAIL] SYNTAX ERROR in {rel}:\n{res.stderr.strip()}\n")
    elif res.stderr and "Warning" not in res.stderr and "ExperimentalWarning" not in res.stderr:
        print(f"[WARN] in {rel}:\n{res.stderr.strip()}\n")
    else:
        print(f"[OK] {rel}")
