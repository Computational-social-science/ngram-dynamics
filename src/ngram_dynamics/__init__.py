"""Reproducible n-gram retrieval and analysis of observed annual ranks."""

from importlib.metadata import version

from temporal_rank import analyze, analyze_csv, common_support, diagnose, finite_observables
from temporal_rank.counts import analyze_v3
from temporal_rank.floor import calibrate_viewer
from temporal_rank.viewer import analyze_viewer
from temporal_rank.inference import rank_confidence
from temporal_rank.revisions import compare_editions
from usage_frequency import fetch, verify
from usage_frequency.profiles import language_profile

__version__ = version("ngram-dynamics")

__all__ = [
    "language_profile", "example_records", "fetch", "verify", "analyze", "analyze_viewer",
    "analyze_csv", "analyze_v3", "common_support",
    "compare_editions", "rank_confidence", "calibrate_viewer", "diagnose", "finite_observables", "__version__",
]


def example_records():
    """Return fresh, invented five-year data with a reversal, zero and missing cell."""
    levels = [(".4", ".2"), (".1", ".3"), ("0", ".2"), (None, ".4"), (".3", ".1")]
    return [dict(group="demo", year=year, variant=name, frequency=value)
            for year, scores in enumerate(levels, 2000)
            for name, value in zip(("A", "B"), scores, strict=True)]
