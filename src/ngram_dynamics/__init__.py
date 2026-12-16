"""Reproducible n-gram retrieval and analysis of observed annual ranks."""

from importlib.metadata import version

from temporal_rank import analyze, diagnose, finite_observables
from temporal_rank.floor import calibrate_viewer
from temporal_rank.viewer import analyze_viewer
from usage_frequency import fetch, verify

__version__ = version("ngram-dynamics")

__all__ = [
    "fetch", "verify", "analyze", "analyze_viewer", "calibrate_viewer", "diagnose", "finite_observables", "__version__",
]
