"""Shared PL/I lexical, margin (columns 2-72), and case-style rules.

Rules enforced on .pli/.inc sources:
  - Non-blank lines start at column 2 or later (at least one leading space) and
    end no later than column 72 (measured in UTF-8 bytes and characters).
  - Keywords, types, and built-in functions/pseudo-variables are lowercase.
  - Public API names keep their canonical StartWithCapitals spelling from specs
    (for example ``UObject_New``); ``PAL_*``, ``USLOT_*``, and generated metadata
    entry names keep their fixed documented spelling.
  - Constants and enum/event/type-tag identifiers keep their spec spelling.
  - All other identifiers (locals, parameters, fields, labels) are lowercase.
"""

from __future__ import annotations

from pathlib import Path

from .model import (
    expected_args_struct,
    meta_prefix,
    signal_constant,
    type_tag_name,
)
from .specio import discover_specs

KEYWORDS = set(
    """
    abs acos addr allocate aligned area asin atan atan2 automatic base based
    begin bin binary bit buffer buffered by call ceiling ceil char character
    clear close collate complex conjg controlled cos cosh cross date datetime
    days dcl decimal declare default define delay dim display do empty end
    endfile entry error exp exports external fetch file fixed float floor
    format free from get goto hex high if imag in index initial inline input
    integer internal iterate key label leave length like limited linkage list
    log log10 log2 low main max min mod on oncode oncond oncondition onfile
    onkey onsource onsubcode open optional options otherwise out output
    package pic picture pointer pos position precision prec print proc
    procedure put rank read real record recursive reorder return returns
    revert rewrite round search select set sign sin sinh size skip sqrt static
    status stop stream string substr sysnull system tan tanh then time
    timestamp title to trim translate unaligned unbuffered value variable
    varying verify when while write
    """.split()
)

TWO_CHAR_OPS = ("->", "<=", ">=", "^=", "||", ":=")


def lex(text: str) -> list[tuple[str, str]]:
    """Tokenize PL/I source preserving whitespace, comments, and strings.

    Kinds: ``ws``, ``nl``, ``pre``, ``cmt``, ``str``, ``id``, ``num``, ``op``,
    ``punc``. Preprocessor directives are kept as one ``pre`` token per line
    so they are never split across records.
    """
    toks: list[tuple[str, str]] = []
    i = 0
    n = len(text)
    line_start = True
    while i < n:
        ch = text[i]
        if ch == "\n":
            toks.append(("nl", "\n"))
            i += 1
            line_start = True
            continue
        if ch in " \t\r":
            j = i
            while j < n and text[j] in " \t\r":
                j += 1
            toks.append(("ws", text[i:j]))
            i = j
            continue
        if line_start and ch == "%":
            j = text.find("\n", i)
            if j == -1:
                j = n
            toks.append(("pre", text[i:j].rstrip(" \t\r")))
            i = j
            line_start = False
            continue
        line_start = False
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j == -1 else j + 2
            toks.append(("cmt", text[i:j]))
            i = j
            continue
        if ch == "'":
            j = i + 1
            while j < n:
                if text[j] == "'":
                    if j + 1 < n and text[j + 1] == "'":
                        j += 2
                        continue
                    j += 1
                    break
                j += 1
            if j < n and text[j] in "xXbB":
                j += 1
            toks.append(("str", text[i:j]))
            i = j
            continue
        if ch.isalpha() or ch == "_":
            j = i + 1
            while j < n and (text[j].isalnum() or text[j] == "_"):
                j += 1
            toks.append(("id", text[i:j]))
            i = j
            continue
        if ch.isdigit():
            j = i + 1
            while j < n and (text[j].isalnum() or text[j] == "."):
                j += 1
            toks.append(("num", text[i:j]))
            i = j
            continue
        matched = False
        for op in TWO_CHAR_OPS:
            if text.startswith(op, i):
                toks.append(("op", op))
                i += 2
                matched = True
                break
        if matched:
            continue
        toks.append(("punc", ch))
        i += 1
    return toks


def byte_len(text: str) -> int:
    return len(text.encode("utf-8"))


def canonical_symbols(root: Path) -> dict[str, str]:
    """Map lowercase identifier -> required canonical spelling for public/constant names."""
    root = Path(root)
    canonical: dict[str, str] = {}

    def add(name: str) -> None:
        canonical[name.lower()] = name

    for prefix in ("USLOT_ALLOC", "USLOT_FREE", "USLOT_SET", "USLOT_INVOKE",
                   "USLOT_MAX", "USLOT_MAX_GET", "USLOT_USED", "UTSLOTS"):
        add(prefix)
    # Cross-module non-spec helpers that use the UType_Method public spelling.
    for helper in ("UCore_Alloc_Bytes", "UCore_Free_Bytes",
                   "UDebug_Get", "UDebug_Init", "UDebug_Set",
                   "UString_Dup_Handle", "UString_From_Bytes",
                   "UTimer_Disconnect_Receiver", "UTimer_Fire_Due"):
        add(helper)
    for slot in range(1, 257):
        add(f"USLOT_{slot:03d}")

    for spec in discover_specs(root / "specs", root=root):
        module = spec.module
        for proc in spec.get("procedures", []):
            add(proc["name"])
        for typedef in spec.get("types", []):
            add(typedef["name"])
            if typedef.get("kind") == "handle":
                add(type_tag_name(typedef["name"]))
            if typedef.get("kind") == "enum":
                for value in typedef.get("values", []):
                    add(value["name"])
        for signal in spec.get("signals", []):
            add(signal_constant(signal["owner"], signal["name"]))
            add(expected_args_struct(signal["owner"], signal["name"]))
            if signal.get("argsStruct"):
                add(signal["argsStruct"])
        for constant in spec.get("constants", []):
            add(constant["name"])
        for event in spec.get("events", []):
            add(event["name"])
        prefix = meta_prefix(module)
        add(f"{prefix}_META")
        for kind in ("PROC", "SIG", "PROP", "CONST", "EVENT"):
            for verb in ("COUNT", "NAME"):
                add(f"{prefix}_{kind}_{verb}")
    return canonical


def case_token(tok: str, canonical: dict[str, str]) -> str:
    """Apply the case rule to one identifier token."""
    low = tok.lower()
    if low in KEYWORDS:
        return low
    if low in canonical:
        return canonical[low]
    return low


def split_long_string(token: str, max_content: int = 48) -> list[str]:
    """Split a long non-hex PL/I character literal into ``'..' || '..'`` tokens."""
    suffix = ""
    body = token
    if len(body) >= 2 and body[-1] in "xXbB" and body[-2] == "'":
        # Hex/binary literal: only split if non-hex (hex strings are short).
        return [token]
    if body.endswith("x") or body.endswith("b"):
        body = body[:-1]
    inner = body[1:-1]
    if byte_len(body) <= 66:
        return [token]
    chunks: list[str] = []
    cur = ""
    i = 0
    while i < len(inner):
        # Keep '' escape pairs together.
        piece = inner[i:i + 2] if inner[i:i + 2] == "''" else inner[i]
        candidate = cur + piece
        if cur and byte_len(candidate) > max_content:
            chunks.append("'" + cur + "'")
            cur = piece
        else:
            cur = candidate
        i += 2 if piece == "''" and inner[i:i + 2] == "''" else 1
    if cur:
        chunks.append("'" + cur + "'")
    result: list[str] = []
    for idx, chunk in enumerate(chunks):
        if idx:
            result.append("||")
        result.append(chunk)
    return result


def code_only_lines(text: str) -> list[str]:
    """Return source lines with comments and string contents blanked out."""
    out: list[str] = []
    for kind, value in lex(text):
        if kind in ("cmt", "str", "pre"):
            out.append("".join(" " if c != "\n" else "\n" for c in value))
        else:
            out.append(value)
    return "".join(out).split("\n")
