"""pcard -- section-aligned structured notes from a scientific PDF.

Reuses the author's measured PDF layout engine (engines/layout/blocks/tables/emit)
and its paragraph-unit model, and adds the note layer: schema, candidates,
verification and rendering.
"""

from .pipeline import parse, parse_to_files  # noqa: F401
from . import protect, units  # noqa: F401
from . import notes, verify_notes, render_notes  # noqa: F401

__all__ = ["parse", "parse_to_files", "protect", "units",
           "notes", "verify_notes", "render_notes"]
__version__ = "1.0.0"
