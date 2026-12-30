"""Conversion issues: everything the converter could not map 1:1.

A converter that silently drops or approximates semantics is dangerous, so every
lossy decision is recorded as a ``ConversionIssue`` and surfaced in the CLI
output and in the optional Markdown report.
"""

from __future__ import annotations

from dataclasses import dataclass

# Severity levels, from least to most serious.
INFO = "info"                    # Mapped faithfully, but worth knowing (e.g. renamed identifier).
APPROXIMATION = "approximation"  # Mapped, but the Ossie semantics differ from Pyramid's.
MANUAL = "manual"                # Could not be translated; needs a human.


@dataclass(frozen=True)
class ConversionIssue:
    severity: str  # One of INFO / APPROXIMATION / MANUAL.
    location: str  # Where in the model, e.g. "metric 'p1_incidents_ytd'".
    message: str   # Human-readable explanation.

    def __str__(self) -> str:
        return f"[{self.severity.upper()}] {self.location}: {self.message}"
