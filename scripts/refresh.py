"""Refresh the public parts of the profile with Python 3.11+ and GitHub CLI."""
from collections import Counter
from datetime import date, timedelta
from html import escape
import json
from pathlib import Path
import subprocess
from xml.etree import ElementTree as ET

import radio

ROOT = Path(__file__).resolve().parents[1]
QUERY = """
query($endCursor: String) {
  user(login: "yunshenya") {
    followers { totalCount }
    contributionsCollection {
      totalCommitContributions totalPullRequestContributions
      totalIssueContributions totalPullRequestReviewContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
    repositories(first: 100, after: $endCursor, ownerAffiliations: OWNER,
                 privacy: PUBLIC, isFork: false) {
      pageInfo { hasNextPage endCursor }
      nodes {
        stargazerCount
        languages(first: 32, orderBy: {field: SIZE, direction: DESC}) {
          totalSize edges { size node { name } }
        }
      }
    }
  }
}
"""


def public_stats():
    # No repository names, messages, branches or contributor identities are queried.
    # Match the signed-out profile, even when gh uses the account's local timezone.
    raw = subprocess.check_output(
        ["gh", "api", "graphql", "--paginate", "--slurp", "-H", "Time-Zone: Etc/UTC", "-f", "query=" + QUERY],
        timeout=90,
    )
    pages = json.loads(raw)
    users = [page["data"]["user"] for page in pages]
    repos = [repo for u in users for repo in u["repositories"]["nodes"]]
    return summarize(users[0], repos)


def summarize(user, repos):
    collection = user["contributionsCollection"]
    calendar = collection["contributionCalendar"]
    weeks = calendar["weeks"]
    days = [d for week in weeks for d in week["contributionDays"]]
    dates = [date.fromisoformat(d["date"]) for d in days]
    counts = [d["contributionCount"] for d in days]
    if (not 52 <= len(weeks) <= 54 or len(days) < 365
            or any(len(w["contributionDays"]) != 7 for w in weeks[:-1])
            or any(b - a != timedelta(days=1) for a, b in zip(dates, dates[1:]))
            or any(n < 0 for n in counts)
            or sum(counts) != calendar["totalContributions"]):
        raise ValueError("Incomplete GitHub contribution calendar")

    streak = longest = active = 0
    for count in counts:
        streak = streak + 1 if count else 0
        longest = max(longest, streak)
        active += bool(count)

    sizes = Counter()
    total = 0
    for repo in repos:
        languages = repo["languages"]
        total += languages["totalSize"]
        for edge in languages["edges"]:
            sizes[edge["node"]["name"]] += edge["size"]
    if total <= 0 or total < sum(sizes.values()):
        raise ValueError("Invalid language totals")
    top = sizes.most_common(4)
    rest = total - sum(n for _, n in top)
    if rest:
        top.append(("其他", rest))
    return dict(
        weeks=weeks, start=dates[0], end=dates[-1], contributions=sum(counts),
        active=active, streak=streak, longest=longest, peak=max(counts),
        commits=collection["totalCommitContributions"],
        prs=collection["totalPullRequestContributions"],
        reviews=collection["totalPullRequestReviewContributions"],
        issues=collection["totalIssueContributions"],
        stars=sum(r["stargazerCount"] for r in repos),
        repos=len(repos), followers=user["followers"]["totalCount"],
        languages=[(name, 100 * size / total) for name, size in top],
    )


def stats_text(s):
    split = " · ".join(f"{escape(name)} {share:.1f}%" for name, share in s["languages"])
    return f"""**{s['start']} 至 {s['end']}** · GitHub 贡献日历（UTC）

- {s['contributions']:,} 次贡献，活跃 {s['active']} 天，单日最高 {s['peak']} 次。
- 截至图中最后一天，连续贡献 {s['streak']} 天，区间内最长 {s['longest']} 天。
- {s['commits']:,} 次提交 · {s['prs']} 个 PR · {s['reviews']} 次评审 · {s['issues']} 个 Issue。
- [自有公开仓库](https://github.com/yunshenya?tab=repositories) {s['repos']} 个（不含 Fork），共 {s['stars']} 颗星 · [关注者](https://github.com/yunshenya?tab=followers) {s['followers']} 人。

按这些仓库的代码字节数统计，{split}。"""


def replace_section(markdown, name, body):
    start = f"<!-- {name}:start -->"
    end = f"<!-- {name}:end -->"
    if markdown.count(start) != 1 or markdown.count(end) != 1 or markdown.index(start) >= markdown.index(end):
        raise ValueError(f"Expected one ordered {name} section")
    before, _, remaining = markdown.partition(start)
    return before + start + "\n" + body + "\n" + end + remaining.partition(end)[2]


def update():
    readme = ROOT / "README.md"
    markdown = readme.read_text(encoding="utf-8")
    s = public_stats()
    assets = radio.render(s)
    markdown = replace_section(markdown, "stats", stats_text(s))
    for svg in assets.values():
        ET.fromstring(svg)
    for filename, svg in assets.items():
        (ROOT / "img" / "live" / filename).write_text(svg, encoding="utf-8")
    readme.write_text(markdown, encoding="utf-8")


if __name__ == "__main__":
    update()
