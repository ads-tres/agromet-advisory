"""The rules that turn weather into advisories.

Plain Python: no database, no network, no clock. Everything a rule needs is in
its two arguments, so the same input always gives the same answer.
"""

from .rules import evaluate
from .types import (
    Advisory,
    Confidence,
    CropWindow,
    Day,
    Finding,
    Product,
    Season,
    Stage,
    Thresholds,
    Weather,
)

__all__ = [
    "Advisory",
    "Confidence",
    "CropWindow",
    "Day",
    "Finding",
    "Product",
    "Season",
    "Stage",
    "Thresholds",
    "Weather",
    "evaluate",
]
