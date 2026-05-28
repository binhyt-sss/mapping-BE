"""UUID helper utilities."""
from __future__ import annotations

import uuid


def generate_uuid() -> str:
    """Generate a random UUID v4 and return it as a string."""
    return str(uuid.uuid4())


