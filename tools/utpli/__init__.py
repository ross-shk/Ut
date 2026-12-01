"""Ut spec-driven generator package (utpligen).

v1 is deliberately dependency-free: the JSON Schema validator in ``validate.py``
implements the subset of draft 2020-12 used by ``specs/spec.schema.json``.
"""

VERSION = "0.1.0"
SCHEMA_VERSION = 1

__all__ = ["VERSION", "SCHEMA_VERSION"]
