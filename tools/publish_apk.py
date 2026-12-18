"""Run the "Publish Android app" workflow on main (version raised, update optional) and wait for it.

    python tools/publish_apk.py

Then `git pull`: the workflow commits "Android app X.Y". The GitHub token comes from git's saved login and is never
printed. If the build fails, its log is saved to apk_build_log.txt in the system temp folder.
"""
import json, os, subprocess, sys, tempfile, time, urllib.error, urllib.request

cred = subprocess.run(["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n", capture_output=True, text=True).stdout
token = dict(line.split("=", 1) for line in cred.splitlines() if "=" in line)["password"]
API = "https://api.github.com/repos/deviprasad1105/EXPENSE_TRACKER"
H = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "User-Agent": "expense-tracker-apk"}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def call(method, path, data=None):
    req = urllib.request.Request(API + path, data=json.dumps(data).encode() if data is not None else None, method=method, headers=H)
    try:
        with urllib.request.urlopen(req) as r:
            body = r.read()
            return json.loads(body) if body else None
    except urllib.error.HTTPError as e:
        sys.exit(f"{method} {path} failed ({e.code}): {e.read().decode()[:300]}")


def follow(url):
    try:
        urllib.request.build_opener(NoRedirect).open(urllib.request.Request(url, headers=H))
    except urllib.error.HTTPError as e:
        return urllib.request.urlopen(e.headers["Location"]).read()


started = time.time()
call("POST", "/actions/workflows/publish-apk.yml/dispatches",
     {"ref": "main", "inputs": {"require": False, "min_version": "", "bump": True}})
run_id = None
for _ in range(30):
    time.sleep(5)
    runs = call("GET", "/actions/workflows/publish-apk.yml/runs?branch=main&event=workflow_dispatch&per_page=1")["workflow_runs"]
    if runs and time.mktime(time.strptime(runs[0]["created_at"], "%Y-%m-%dT%H:%M:%SZ")) - time.timezone >= started - 60:
        run_id = runs[0]["id"]
        break
if not run_id:
    sys.exit("The run didn't start")
print("run:", f"https://github.com/deviprasad1105/EXPENSE_TRACKER/actions/runs/{run_id}", flush=True)
while (run := call("GET", f"/actions/runs/{run_id}"))["status"] != "completed":
    time.sleep(30)
print("result:", run["conclusion"])
if run["conclusion"] != "success":
    for job in call("GET", f"/actions/runs/{run_id}/jobs")["jobs"]:
        for step in job["steps"]:
            if step.get("conclusion") == "failure":
                print("failed step:", step["name"])
        if job.get("runner_name"):
            log = follow(f"{API}/actions/jobs/{job['id']}/logs").decode("utf-8", "replace")
            path = os.path.join(tempfile.gettempdir(), "apk_build_log.txt")
            open(path, "w", encoding="utf-8").write(log)
            print("log saved:", path)
    sys.exit(1)
