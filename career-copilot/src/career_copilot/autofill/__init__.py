"""
Autofill package - portal adapters and shared engine.
"""

from .engine import AutofillEngine
from .mapper import FieldMapper
from .drift import DriftDetector
from .answer_bank import AnswerBank
from .adapters.base import BaseAdapter
from .adapters.greenhouse import GreenhouseAdapter
from .adapters.lever import LeverAdapter
from .adapters.ashby import AshbyAdapter
from .adapters.workday import WorkdayAdapter
from .adapters import get_adapter_for_url

__all__ = [
    "AutofillEngine",
    "FieldMapper",
    "DriftDetector",
    "AnswerBank",
    "BaseAdapter",
    "GreenhouseAdapter",
    "LeverAdapter",
    "AshbyAdapter",
    "WorkdayAdapter",
    "get_adapter_for_url",
]