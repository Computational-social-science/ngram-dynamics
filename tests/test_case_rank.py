"""Integrity checks for the public 45-form case-rank fixture."""

import csv
from decimal import Decimal
from hashlib import sha256
from html.parser import HTMLParser
from itertools import combinations
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "docs" / "case-rank.csv"
HTML_PATH = ROOT / "docs" / "case-rank.html"
INDEX_PATH = ROOT / "docs" / "index.html"
README_PATH = ROOT / "README.md"
PUBLISHED_URL = "https://computational-social-science.github.io/ngram-dynamics/case-rank.html"
EXPECTED_CSV_SHA256 = "64e4d3f14959c91e53a76ebd405709111820547fb60720422d2bd423fbee9333"
YEARS = tuple(range(1800, 2023))
FORMS = (
    "the", "am", "is", "are", "was", "were", "to", "of", "and", "a", "in", "that",
    "I", "it", "for", "not", "on", "with", "he", "as", "you", "do", "at",
    "The", "Am", "Is", "Are", "Was", "Were", "To", "Of", "And", "A", "In", "That",
    "It", "For", "Not", "On", "With", "He", "As", "You", "Do", "At",
)
PAIRS = tuple([[i, i + 23] for i in range(12)] + [[None, 12]] + [[i, i + 22] for i in range(13, 23)])
EXPECTED_CROSSINGS_2008_2009 = {
    ("are", "I"), ("are", "it"), ("was", "on"), ("a", "in"),
    ("Am", "Are"), ("Of", "Do"), ("It", "He"),
}


class ObservationScriptParser(HTMLParser):
    """Collect the contents of the one public observation JSON script."""

    def __init__(self):
        super().__init__()
        self.matches = []
        self._capture = False
        self._parts = []

    def handle_starttag(self, tag, attrs):
        if tag != "script":
            return
        attrs = dict(attrs)
        if attrs.get("id") == "nd-observations" and attrs.get("type") == "application/json":
            if self._capture or self.matches:
                raise AssertionError("duplicate nd-observations script")
            self._capture = True
            self._parts = []

    def handle_data(self, data):
        if self._capture:
            self._parts.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._capture:
            self.matches.append("".join(self._parts))
            self._capture = False


class CaseRankFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = CSV_PATH.read_bytes()
        if sha256(raw).hexdigest() != EXPECTED_CSV_SHA256:
            raise AssertionError("case-rank.csv SHA-256 differs from the published fixture")
        with CSV_PATH.open(encoding="utf-8", newline="") as stream:
            cls.table = list(csv.reader(stream, strict=True))
        parser = ObservationScriptParser()
        parser.feed(HTML_PATH.read_text(encoding="utf-8"))
        parser.close()
        if len(parser.matches) != 1:
            raise AssertionError("expected exactly one nd-observations JSON script")
        cls.payload = json.loads(parser.matches[0], parse_float=Decimal)

    def test_roster_years_and_pairs(self):
        self.assertEqual(len(self.table), 224)
        self.assertEqual(self.table[0], ["Year", *FORMS])
        years = [int(row[0]) for row in self.table[1:]]
        self.assertEqual(years, list(YEARS))
        self.assertEqual(self.payload["words"], list(FORMS))
        self.assertEqual(self.payload["pairs"], [list(pair) for pair in PAIRS])

    def test_observations_match_csv_exactly(self):
        observations = self.payload["observations"]
        self.assertEqual(len(observations), len(YEARS))
        for index, (year, row) in enumerate(zip(YEARS, observations)):
            self.assertIsInstance(row, list)
            self.assertEqual(len(row), 46)
            self.assertEqual(row[0], year)
            csv_values = [Decimal(token) for token in self.table[index + 1][1:]]
            json_values = row[1:]
            self.assertTrue(all(isinstance(value, Decimal) for value in json_values))
            self.assertTrue(all(value.is_finite() and value > 0 for value in json_values))
            self.assertEqual(json_values, csv_values)
            self.assertEqual(len(set(json_values)), len(FORMS), f"ties in {year}")

    def test_known_2008_2009_ranks_and_crossings(self):
        by_year = {row[0]: dict(zip(FORMS, row[1:])) for row in self.payload["observations"]}
        ranks = {}
        for year in (2008, 2009):
            ordered = sorted(FORMS, key=lambda word: by_year[year][word], reverse=True)
            self.assertEqual(len(set(by_year[year].values())), len(FORMS))
            ranks[year] = {word: rank for rank, word in enumerate(ordered, 1)}
        self.assertEqual((ranks[2008]["a"], ranks[2008]["in"]), (6, 5))
        self.assertEqual((ranks[2009]["a"], ranks[2009]["in"]), (5, 6))
        self.assertEqual((ranks[2008]["are"], ranks[2008]["were"]), (15, 22))
        self.assertEqual((ranks[2009]["are"], ranks[2009]["were"]), (17, 22))
        crossings = set()
        for left, right in combinations(FORMS, 2):
            before = by_year[2008][left] - by_year[2008][right]
            after = by_year[2009][left] - by_year[2009][right]
            if before * after < 0:
                crossings.add((left, right))
        self.assertEqual(crossings, EXPECTED_CROSSINGS_2008_2009)

    def test_rank_preserving_transitions_detect_prefix_changes(self):
        annual = {
            int(row[0]): {word: Decimal(value) for word, value in zip(FORMS, row[1:])}
            for row in self.table[1:]
        }
        ranks = {}
        prefixes = {}
        for year in YEARS:
            order = sorted(FORMS, key=lambda word: annual[year][word], reverse=True)
            self.assertEqual(len(set(annual[year].values())), len(FORMS))
            ranks[year] = {word: place for place, word in enumerate(order, 1)}
            prefixes[year] = {word: set(order[:place - 1]) for place, word in enumerate(order, 1)}

        transitions = 0
        same_rank = 0
        changed_prefix = []
        for year in YEARS[1:]:
            for word in FORMS:
                transitions += 1
                if ranks[year - 1][word] == ranks[year][word]:
                    same_rank += 1
                    before = prefixes[year - 1][word]
                    after = prefixes[year][word]
                    if before != after:
                        changed_prefix.append((year, word, ranks[year][word], after - before, before - after))
        self.assertEqual(transitions, 9990)
        self.assertEqual(same_rank, 7927)
        self.assertEqual(len(changed_prefix), 89)
        changed_prefix.sort(key=lambda item: (item[0], item[1].encode("ascii")))
        first = changed_prefix[0]
        self.assertEqual(first, (1801, "The", 17, {"on"}, {"not"}))

    def test_public_links(self):
        index_html = INDEX_PATH.read_text(encoding="utf-8")
        readme = README_PATH.read_text(encoding="utf-8")
        self.assertRegex(index_html, r"href=[\"']case-rank\.html(?:#[^\"']*)?[\"']")
        self.assertIn(PUBLISHED_URL, readme)


if __name__ == "__main__":
    unittest.main()
