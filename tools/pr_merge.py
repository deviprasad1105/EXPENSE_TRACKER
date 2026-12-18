"""Open a PR for a pushed branch, and with --merge squash-merge it.

    python tools/pr_merge.py BRANCH "TITLE" BODY_FILE [--merge]

The GitHub token comes from git's saved login (git credential fill) and is never printed.
"""
import json, subprocess, sys, urllib.error, urllib.request

branch, title, body_file = sys.argv[1:4]
body = open(body_file, encoding="utf-8").read()
cred = subprocess.run(["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n", capture_output=True, text=True).stdout
token = dict(line.split("=", 1) for line in cred.splitlines() if "=" in line)["password"]
API = "https://api.github.com/repos/deviprasad1105/EXPENSE_TRACKER"


def call(method, path, data=None):
    req = urllib.request.Request(API + path, data=json.dumps(data).encode() if data is not None else None, method=method,
                                 headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                          "User-Agent": "expense-tracker-pr"})
    try:
        with urllib.request.urlopen(req) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"{method} {path} failed ({e.code}): {e.read().decode()[:300]}")


existing = call("GET", f"/pulls?head=deviprasad1105:{branch}&state=open")
pr = existing[0] if existing else call("POST", "/pulls", {"title": title, "head": branch, "base": "main", "body": body})
print("PR:", pr["html_url"])
if "--merge" in sys.argv:
    out = call("PUT", f"/pulls/{pr['number']}/merge", {"merge_method": "squash", "commit_title": f"{title} (#{pr['number']})"})
    print("merged:", out.get("merged"), out.get("sha", "")[:7])
