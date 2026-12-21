"""
Portal Adapters - one per supported portal.
"""

from urllib.parse import urlsplit

from .ashby import AshbyAdapter
from .base import BaseAdapter, FormField
from .greenhouse import GreenhouseAdapter
from .lever import LeverAdapter
from .workday import WorkdayAdapter

__all__ = [
    "BaseAdapter",
    "FormField",
    "GreenhouseAdapter",
    "LeverAdapter",
    "AshbyAdapter",
    "WorkdayAdapter",
]


def get_adapter_for_url(url: str) -> BaseAdapter | None:
    """Factory to get an adapter only for a trusted HTTPS ATS host."""
    parsed = urlsplit(url)
    if parsed.scheme.lower() != "https" or not parsed.hostname:
        return None
    host = parsed.hostname.lower().rstrip(".")

    if host in {"boards.greenhouse.io", "job-boards.greenhouse.io"}:
        return GreenhouseAdapter()
    if host == "jobs.lever.co":
        return LeverAdapter()
    if host == "jobs.ashbyhq.com":
        return AshbyAdapter()
    if host == "myworkdayjobs.com" or host.endswith(".myworkdayjobs.com"):
        return WorkdayAdapter()
    if host == "workday.com" or host.endswith(".workday.com"):
        return WorkdayAdapter()

    return None
