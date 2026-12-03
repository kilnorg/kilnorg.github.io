#!/usr/bin/env python3
"""Write stats.json for the home page: commits in the last 30 days, all-time
commits and the last push, over the organisation's public repositories.

Runs in the Pages workflow with GH_TOKEN set, so visitors never call the
GitHub API themselves (its anonymous limit is 60 requests an hour per IP).
"""
import datetime, json, os, re, sys, urllib.error, urllib.request

ORG = "taocilinux"
API = "https://api.github.com/"


def get(path):
    req = urllib.request.Request(API + path, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + os.environ["GH_TOKEN"],
        "X-GitHub-Api-Version": "2022-11-28",
    })
    with urllib.request.urlopen(req) as r:
        return json.load(r), r.headers.get("Link") or ""


def count(path):
    """Number of items behind a paginated list, from one request."""
    sep = "&" if "?" in path else "?"
    try:
        items, link = get(path + sep + "per_page=1")
    except urllib.error.HTTPError as e:
        if e.code == 409:  # empty repository
            return 0
        raise
    m = re.search(r'[?&]page=(\d+)>; rel="last"', link)
    return int(m.group(1)) if m else len(items)


def main(out):
    repos, page = [], 1
    while True:
        batch, _ = get(f"orgs/{ORG}/repos?type=public&per_page=100&page={page}")
        repos += batch
        if len(batch) < 100:
            break
        page += 1
    repos = [r for r in repos if not r["archived"] and not r["fork"]]
    since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    recent = total = 0
    for r in repos:
        base = f"repos/{ORG}/{r['name']}/commits"
        recent += count(f"{base}?since={since}")
        total += count(base)
    last = max(repos, key=lambda r: r["pushed_at"])
    stats = {
        "commits_30d": recent,
        "commits_total": total,
        "repos": len(repos),
        "last_push": last["pushed_at"],
        "last_repo": last["name"],
        "generated": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    with open(out, "w") as f:
        json.dump(stats, f, indent=1)
    print(json.dumps(stats))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "stats.json")
