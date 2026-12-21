"""Module de génération SQL PostgreSQL pour le langage RailKPI."""

from __future__ import annotations

from .generator import SQLGenerationError, SQLGenerator, SQLResult

__all__ = [
    "SQLGenerator",
    "SQLResult",
    "SQLGenerationError",
]
