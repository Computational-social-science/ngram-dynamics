"""Reproducible n-gram retrieval and analysis of observed annual ranks."""

from importlib.metadata import version

from temporal_rank import analyze, diagnose
from temporal_rank.floor import calibrate_viewer
from temporal_rank.viewer import analyze_viewer
from usage_frequency import fetch, verify

__version__ = version("ngram-dynamics")

__all__ = [
    "fetch", "verify", "analyze", "analyze_viewer", "calibrate_viewer", "diagnose", "__version__",
]
