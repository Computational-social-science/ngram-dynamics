"""Temporal Rank Dynamics (TRD) for observed annual rankings."""

from .api import analyze, fit_trend, turning_years
from .turning import Unresolved, summarize_takeovers, terminal_support
from .area import integrate
from .measures import from_group
from .dynamics import rank_crossings, sorting_loss
from .diagnostics import common_support, diagnose
from .finite import finite_observables
from .sources import analyze_csv

OPERATOR_NAME = "Temporal Rank Dynamics"
OPERATOR_ABBREVIATION = "TRD"
__version__ = "0.3.1"

__all__ = ["turning_years", "Unresolved",
           "summarize_takeovers", "terminal_support",
           "analyze", "analyze_csv", "common_support", "diagnose", "finite_observables",
           "fit_trend", "integrate", "from_group", "rank_crossings", "sorting_loss",
           "OPERATOR_NAME", "OPERATOR_ABBREVIATION", "__version__"]
