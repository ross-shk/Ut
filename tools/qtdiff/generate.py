from __future__ import annotations

import random
from typing import Any

ALPHABET = (
    b"", b"a", b"banana", b"abc\x00def", "é".encode(),
    "aébé".encode(), b"aaaa", b"\xff\x00a",
)


def generate_cases(seed: int, count: int) -> dict[str, Any]:
    if isinstance(seed, bool) or not isinstance(seed, int) or seed < 0:
        raise ValueError("seed must be a nonnegative integer")
    if isinstance(count, bool) or not isinstance(count, int) or count <= 0:
        raise ValueError("count must be a positive integer")
    randomizer = random.Random(seed)
    cases: list[dict[str, Any]] = []
    operations = ("ustring.index_of", "ustring.mid", "urect.contains", "urect.intersected")
    for index in range(count):
        op = operations[index % len(operations)]
        case_id = f"generated.{seed}.{index:05d}"
        if op == "ustring.index_of":
            haystack = randomizer.choice(ALPHABET)
            needle = randomizer.choice(ALPHABET)
            args = {
                "haystack": haystack.hex(), "needle": needle.hex(),
                "from": randomizer.randint(0, len(haystack)),
            }
        elif op == "ustring.mid":
            source = randomizer.choice(ALPHABET)
            args = {
                "source": source.hex(), "pos": randomizer.randint(0, len(source)),
                "count": randomizer.randint(0, len(source) + 4),
            }
        elif op == "urect.contains":
            args = {
                "rect": {
                    "x": randomizer.randint(-1000, 1000),
                    "y": randomizer.randint(-1000, 1000),
                    "w": randomizer.randint(-5, 30),
                    "h": randomizer.randint(-5, 30),
                },
                "px": randomizer.randint(-1020, 1040),
                "py": randomizer.randint(-1020, 1040),
            }
        else:
            def rect() -> dict[str, int]:
                return {
                    "x": randomizer.randint(-100, 100),
                    "y": randomizer.randint(-100, 100),
                    "w": randomizer.randint(-10, 50),
                    "h": randomizer.randint(-10, 50),
                }
            args = {"left": rect(), "right": rect()}
        cases.append({"id": case_id, "op": op, "args": args})
    return {"schema": 1, "domain": "core", "cases": cases}
