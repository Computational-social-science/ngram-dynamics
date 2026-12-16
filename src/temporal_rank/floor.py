"""Calibrate positive inputs for logarithms within a single source and window."""

import csv
import io
from dataclasses import asdict, dataclass
from decimal import Context, Decimal, Inexact, MAX_EMAX, MIN_EMIN, localcontext
from pathlib import Path

from .inputs import fraction


@dataclass(frozen=True)
class FloorScope:
    """Identify the corpus, immutable source snapshot, and inclusive calendar."""

    corpus: str
    snapshot: str
    start_year: int
    endpoint: int

    def __post_init__(self):
        if any(not isinstance(value, str) or not value.strip() for value in (self.corpus, self.snapshot)):
            raise ValueError("A log floor requires a nonblank corpus and snapshot identifier")
        if (type(self.start_year) is not int or type(self.endpoint) is not int
                or self.start_year > self.endpoint):
            raise ValueError("A log floor requires a valid inclusive annual window")


@dataclass(frozen=True)
class FloorCalibration:
    scope: FloorScope
    panel: str
    min_positive: Decimal | None
    epsilon: Decimal | None
    missing: int
    zero: int
    positive: int

    def as_dict(self):
        """Export calibration metadata with exact decimal strings."""
        return dict(
            scope=asdict(self.scope), panel=self.panel,
            status="calibrated" if self.epsilon is not None else "no_positive_observation",
            min_positive=str(self.min_positive) if self.min_positive is not None else None,
            epsilon=str(self.epsilon) if self.epsilon is not None else None,
            coverage=dict(missing=self.missing, zero=self.zero, positive=self.positive),
        )

    def log_input(self, value, *, scope: FloorScope):
        """Supply a separate positive Decimal input, or None if unsupported."""
        if scope != self.scope:
            raise ValueError("Log input scope differs from the calibration scope")
        exact = fraction(value)
        if exact is None:
            return None
        if exact == 0:
            return self.epsilon
        if self.min_positive is None or exact < self.min_positive:
            raise ValueError("Positive log input lies below or lacks a frozen calibration minimum")
        return exact


def _calibrate(frequencies, scope, panel):
    if not isinstance(scope, FloorScope):
        raise ValueError("Expected a FloorScope for log floor calibration")
    minimum = None
    missing = zero = positive = 0
    for raw in frequencies:
        value = fraction(raw)
        if value is None:
            missing += 1
        elif value == 0:
            zero += 1
        else:
            positive += 1
            if minimum is None or value < minimum:
                minimum = value

    epsilon = None
    if minimum is not None:
        # Halving needs at most one more significant digit than the input.
        # Use the Decimal implementation's full exponent range and trap rounding.
        with localcontext(Context(prec=len(minimum.as_tuple().digits) + 1,
                                  Emin=MIN_EMIN, Emax=MAX_EMAX, traps=[Inexact])):
            try:
                epsilon = minimum / 2
            except Inexact as error:
                raise ValueError("The exact log floor is outside the Decimal representation") from error
    return FloorCalibration(scope, panel, minimum, epsilon, missing, zero, positive)


def calibrate_floor(frequencies, *, scope: FloorScope):
    """Calibrate over annual fractions already restricted to the declared scope.

    Raw values carry no provenance. The caller supplies one source panel and
    includes in-scope missing cells as None or blank values for coverage.
    """
    return _calibrate(frequencies, scope, "supplied_annual_fractions")


def calibrate_report(report, *, scope: FloorScope):
    """Pool all annual cells across groups of a single-source dynamics report."""
    if not isinstance(scope, FloorScope):
        raise ValueError("Expected a FloorScope for log floor calibration")
    if report.get("method") != "dynamics":
        raise ValueError("Log floor calibration requires a Temporal Rank Dynamics analysis report")
    if (report["start_year"], report["endpoint"]) != (scope.start_year, scope.endpoint):
        raise ValueError("Report window differs from the log floor calibration scope")
    if "viewer_source" in report:
        raise ValueError("Use calibrate_viewer to include the full queried Viewer panel")
    values = (value for group in report["groups"] for row in group["years"]
              for value in row["fractions"].values())
    return _calibrate(values, scope, "supplied_report_panel")


def calibrate_viewer(directory, *, scope: FloorScope):
    """Pool a verified snapshot's primary family channels and individual terms.

    The calibration population is the available queried panel in the supplied
    years. Family bracket controls are excluded.
    """
    from .viewer import _verify

    if not isinstance(scope, FloorScope):
        raise ValueError("Expected a FloorScope for log floor calibration")
    manifest, snapshot, annual = _verify(Path(directory))
    config = manifest["config"]
    if (config["corpus"], snapshot) != (scope.corpus, scope.snapshot):
        raise ValueError("Verified Viewer source differs from the log floor calibration scope")
    if not config["start_year"] <= scope.start_year <= scope.endpoint <= config["end_year"]:
        raise ValueError("Log floor window is outside the verified Viewer calendar")
    rows = csv.DictReader(io.StringIO(annual.decode("utf-8"), newline=""))
    values = (row["fraction"] for row in rows
              if row["channel"] in {"term", "closed", "hyphen", "open"}
              and scope.start_year <= int(row["year"]) <= scope.endpoint)
    return _calibrate(values, scope, "verified_viewer_queried_panel")
