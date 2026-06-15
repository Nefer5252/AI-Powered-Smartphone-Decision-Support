"""Saved-analysis persistence interface."""

from src.saved_analysis.service import (
    delete_analysis,
    get_analysis,
    list_analyses,
    rename_analysis,
    save_analysis,
)

__all__ = [
    "delete_analysis",
    "get_analysis",
    "list_analyses",
    "rename_analysis",
    "save_analysis",
]
