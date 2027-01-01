"""Offline checks for the data and markup published by refresh.py."""
from datetime import date, timedelta
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

import radio
import refresh


def sample(last_counts=(1, 1, 1, 0, 4, 2)):
    start = date(2025, 1, 5)
    counts = [0] * (365 - len(last_counts)) + list(last_counts)
    days = [
        dict(date=str(start + timedelta(days=i)), contributionCount=n,
             contributionLevel="FIRST_QUARTILE" if n else "NONE")
        for i, n in enumerate(counts)
    ]
    calendar = dict(
        totalContributions=sum(counts),
        weeks=[dict(contributionDays=days[i:i + 7]) for i in range(0, len(days), 7)],
    )
    user = dict(
        followers=dict(totalCount=8),
        contributionsCollection=dict(
            contributionCalendar=calendar, totalCommitContributions=4,
            totalIssueContributions=1, totalPullRequestContributions=1,
            totalPullRequestReviewContributions=1,
        ),
    )
    repos = [
        dict(stargazerCount=5, languages=dict(totalSize=80, edges=[dict(size=75, node=dict(name="Rust"))])),
        dict(stargazerCount=3, languages=dict(totalSize=20, edges=[dict(size=20, node=dict(name="A&B"))])),
    ]
    return user, repos


class ProfileTests(unittest.TestCase):
    def test_streaks_and_bytes(self):
        stats = refresh.summarize(*sample())
        self.assertEqual((stats["longest"], stats["streak"], stats["active"]), (3, 2, 5))
        self.assertEqual((stats["peak"], stats["contributions"], stats["stars"]), (4, 9, 8))
        self.assertEqual(stats["languages"], [("Rust", 75), ("A&B", 20), ("其他", 5)])
        self.assertEqual(refresh.summarize(*sample((3, 0)))["streak"], 0)

    def test_svg_and_motion_fallback(self):
        for counts in [(), (0, 2, 3, 1)]:
            assets = radio.render(refresh.summarize(*sample(counts)))
            for xml in assets.values():
                ET.fromstring(xml)
                self.assertNotIn("<script", xml)
            self.assertIn("prefers-reduced-motion", assets["cat.svg"])
            self.assertEqual(assets["cat.svg"].count('class="star"'), sum(n > 0 for n in counts))
            self.assertNotIn("animateMotion", assets["cat-still.svg"])
            self.assertEqual(assets["cat-still.svg"].count("<rect"), assets["cat.svg"].count("<rect"))

    def test_invalid_data_cannot_replace_calendar(self):
        user, repos = sample()
        with self.assertRaises(ValueError):
            refresh.summarize(user, [])
        calendar = user["contributionsCollection"]["contributionCalendar"]
        calendar["weeks"][0]["contributionDays"].pop()
        with self.assertRaises(ValueError):
            refresh.summarize(user, repos)

    def test_markers_are_scoped_and_idempotent(self):
        doc = "A<!-- x:start -->old<!-- x:end -->B"
        result = refresh.replace_section(doc, "x", "new")
        self.assertEqual(result, "A<!-- x:start -->\nnew\n<!-- x:end -->B")
        self.assertEqual(refresh.replace_section(result, "x", "new"), result)
        for bad in ["", doc + doc, "<!-- x:end --><!-- x:start -->"]:
            with self.assertRaises(ValueError):
                refresh.replace_section(bad, "x", "")

    def test_refresh_only_publishes_stats(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            live = root / "img/live"
            live.mkdir(parents=True)
            doc = root / "README.md"
            doc.write_text("intro\n<!-- stats:start --><!-- stats:end -->\nabout")
            stats = refresh.summarize(*sample())
            with (patch.object(refresh, "ROOT", root),
                  patch.object(refresh, "public_stats", return_value=stats)):
                refresh.update()
                result = doc.read_text()
                refresh.update()
            self.assertEqual(result, doc.read_text())
            self.assertEqual(result, "intro\n<!-- stats:start -->\n" + refresh.stats_text(stats)
                             + "\n<!-- stats:end -->\nabout")
            self.assertEqual({p.name for p in live.iterdir()}, {
                "activity.svg", "languages.svg", "awards.svg", "cat.svg", "cat-still.svg"
            })
