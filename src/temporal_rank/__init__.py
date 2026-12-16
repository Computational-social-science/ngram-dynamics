"""Temporal Rank Dynamics (TRD) for observed annual rankings."""

from .api import analyze, fit_trend
from .area import integrate
from .measures import from_group
from .diagnostics import diagnose
from .finite import finite_observables

OPERATOR_NAME = "Temporal Rank Dynamics"
OPERATOR_ABBREVIATION = "TRD"
__version__ = "0.3.0"

__all__ = ["analyze", "diagnose", "finite_observables", "fit_trend", "integrate", "from_group",
           "OPERATOR_NAME", "OPERATOR_ABBREVIATION", "__version__"]
