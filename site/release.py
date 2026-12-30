"""Prints what the page needs to know about the latest release, so visitors' browsers don't have to ask GitHub."""
import json, subprocess

def ask(path): return json.loads(subprocess.check_output(["gh", "api", path]))

repo = "repos/RMoura98/blood-iptv"
r = ask(repo + "/releases/latest")
print(json.dumps({"version": r["tag_name"].lstrip("v"), "stars": ask(repo)["stargazers_count"],
                  "files": {a["name"]: a["size"] for a in r["assets"]}}, indent=1))
