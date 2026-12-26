"""Build the profile card from public repositories only."""
import json
import os
import re
from collections import Counter
from html import escape
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

owner = "tasaddaqbinsadiq-debug"
headers = {"User-Agent": "profile-stats"}
if os.getenv("GH_TOKEN"):
    headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]


def get(path):
    request = Request("https://api.github.com/" + path, headers=headers)
    with urlopen(request, timeout=30) as response:
        return json.load(response), response.headers.get("Link", "")


def projects():
    page = 1
    while True:
        rows, links = get(f"users/{owner}/repos?type=owner&per_page=100&page={page}")
        for repo in rows:
            if not repo["private"] and repo["name"].lower() != owner:
                yield repo["full_name"]
        if 'rel="next"' not in links:
            return
        page += 1


def commit_count(repo):
    try:
        items, links = get(f"repos/{repo}/commits?per_page=1")
    except HTTPError as error:
        if error.code == 409 and b"Git Repository is empty" in error.read():
            return 0
        raise
    last = re.search(r'[?&]page=(\d+)[^>]*>; rel="last"', links)
    if not last and 'rel="next"' in links:
        raise ValueError("Missing last page for " + repo)
    return int(last[1]) if last else len(items)


def card(count, commits, languages):
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="202" '
             'viewBox="0 0 1000 202" font-family="DejaVu Sans, sans-serif" fill="#f4f8ff">',
             '<defs><linearGradient id="bg"><stop stop-color="#0a1426"/>'
             '<stop offset="1" stop-color="#132b43"/></linearGradient></defs>',
             '<rect width="1000" height="202" rx="18" fill="url(#bg)"/>']
    for x, number, label in [(40, count, "Project repositories"),
                             (380, commits, "Default branch commits"),
                             (740, len(languages), "Languages detected")]:
        parts.append(f'<text x="{x}" y="61" font-size="38" fill="#5cf5cc" font-weight="700">{number:02}</text>')
        parts.append(f'<text x="{x}" y="92" font-size="19" fill="#c3d6ec">{label}</text>')
    total = sum(languages.values())
    groups = languages.most_common(3)
    if len(languages) > 3:
        groups.append(("Other", total - sum(n for _, n in groups)))
    left = 40
    for i, (name, size) in enumerate(groups):
        color = ["#77baff", "#5cf5cc", "#be9aff", "#ffc579"][i]
        width = 920 * size / total
        x = 46 + i * 236
        label = f"{name}  {size / total:.1%}"
        font = min(19, 315 // len(label))
        parts.append(f'<rect x="{left:.2f}" y="119" width="{max(0, width-2):.2f}" height="12" rx="3" fill="{color}"/>')
        parts.append(f'<circle cx="{x}" cy="165" r="6" fill="{color}"/>')
        parts.append(f'<text x="{x+16}" y="172" font-size="{font}">{escape(label)}</text>')
        left += width
    return "\n".join(parts + ["</svg>", ""])


if __name__ == "__main__":
    repos = list(projects())
    languages = Counter()
    commits = 0
    for repo in repos:
        commits += commit_count(repo)
        languages.update(get(f"repos/{repo}/languages")[0])
    print(len(repos), "projects,", commits, "commits,", len(languages), "languages")
    Path("assets/stats.svg").write_text(card(len(repos), commits, languages), encoding="utf-8")
