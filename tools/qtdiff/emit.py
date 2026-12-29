from __future__ import annotations

from typing import Any, Callable

from .model import Case, CaseFile, validate_golden


def int32(value: Any, field: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field} must be an int32")
    if not -(2 ** 31) <= value < 2 ** 31:
        raise ValueError(f"{field} is outside int32")
    return value


def pli_bytes(hex_text: str) -> str:
    if not isinstance(hex_text, str):
        raise ValueError("byte value must be a hexadecimal string")
    try:
        raw = bytes.fromhex(hex_text)
    except ValueError as error:
        raise ValueError("byte value contains non-hexadecimal characters") from error
    if raw.hex() != hex_text.lower():
        raise ValueError("byte value contains non-hexadecimal characters")
    return "''" if not raw else f"'{raw.hex()}'x"


def _rect(value: Any, label: str) -> dict[str, int]:
    if not isinstance(value, dict) or set(value) != {"x", "y", "w", "h"}:
        raise ValueError(f"invalid rectangle for {label}")
    return {key: int32(value[key], key) for key in ("x", "y", "w", "h")}


def emit_index_of(case: Case, result: dict[str, Any]) -> str:
    args = case.args
    if (set(args) != {"haystack", "needle", "from"}
            or set(result) != {"kind", "value"}
            or result.get("kind") != "int32"):
        raise ValueError(f"invalid index_of adapter data for {case.id}")
    from_pos = int32(args["from"], "from")
    expected = int32(result["value"], "expected result")
    haystack = pli_bytes(args["haystack"])
    needle = pli_bytes(args["needle"])
    return f"""  begin;
    dcl s pointer;
    dcl n pointer;
    dcl actual fixed bin(31);
    dcl before fixed bin(31);
    before = failures;
    s = UString_From_Utf8({haystack});
    n = UString_From_Utf8({needle});
    if s = null() | n = null() then do;
      put skip list(
        'FAIL {case.id}: constructor');
      failures = failures + 1;
    end;
    else do;
      actual = UString_Index_Of(s, n, {from_pos});
      if actual ^= {expected} then do;
        put skip list(
          'FAIL {case.id}: value');
        put skip list('expected ', {expected}, ' actual ', actual);
        failures = failures + 1;
      end;
    end;
    if s ^= null() then call UString_Delete(s);
    if n ^= null() then call UString_Delete(n);
    if failures = before then
      put skip list('PASS {case.id}');
  end;"""


def emit_mid(case: Case, result: dict[str, Any]) -> str:
    args = case.args
    if (set(args) != {"source", "pos", "count"}
            or set(result) != {"kind", "hex"}
            or result.get("kind") != "bytes"):
        raise ValueError(f"invalid mid adapter data for {case.id}")
    pos = int32(args["pos"], "pos")
    count = int32(args["count"], "count")
    source = pli_bytes(args["source"])
    expected_bytes = pli_bytes(result["hex"])
    return f"""  begin;
    dcl s pointer;
    dcl actual pointer;
    dcl expected pointer;
    dcl before fixed bin(31);
    before = failures;
    s = UString_From_Utf8({source});
    expected = UString_From_Utf8({expected_bytes});
    actual = UString_Mid(s, {pos}, {count});
    if s = null() | actual = null() | expected = null() then do;
      put skip list(
        'FAIL {case.id}: null result');
      failures = failures + 1;
    end;
    else if UString_Compare(actual, expected) ^= 0 then do;
      put skip list(
        'FAIL {case.id}: bytes');
      put skip list('expected length ', UString_Length(expected));
      put skip list('actual length ', UString_Length(actual));
      failures = failures + 1;
    end;
    if s ^= null() then call UString_Delete(s);
    if actual ^= null() then call UString_Delete(actual);
    if expected ^= null() then call UString_Delete(expected);
    if failures = before then
      put skip list('PASS {case.id}');
  end;"""


def emit_contains(case: Case, result: dict[str, Any]) -> str:
    args = case.args
    if (set(args) != {"rect", "px", "py"}
            or set(result) != {"kind", "value"}
            or result.get("kind") != "int32"):
        raise ValueError(f"invalid contains adapter data for {case.id}")
    values = _rect(args["rect"], case.id)
    px = int32(args["px"], "px")
    py = int32(args["py"], "py")
    expected = int32(result["value"], "expected result")
    return f"""  begin;
    dcl 1 r like URect;
    dcl actual fixed bin(31);
    dcl before fixed bin(31);
    before = failures;
    r.x = {values['x']};
    r.y = {values['y']};
    r.width = {values['w']};
    r.height = {values['h']};
    actual = URect_Contains(addr(r), {px}, {py});
    if actual ^= {expected} then do;
      put skip list(
        'FAIL {case.id}: predicate');
      put skip list('expected ', {expected}, ' actual ', actual);
      failures = failures + 1;
    end;
    if failures = before then
      put skip list('PASS {case.id}');
  end;"""


def emit_intersected(case: Case, result: dict[str, Any]) -> str:
    args = case.args
    if (set(args) != {"left", "right"}
            or not isinstance(result, dict)
            or result.get("kind") != "rect"):
        raise ValueError(f"invalid intersected adapter data for {case.id}")
    if (not isinstance(result, dict) or set(result) != {"kind", "rc", "value"}
            or not isinstance(result["value"], list) or len(result["value"]) != 4):
        raise ValueError(f"invalid rectangle result for {case.id}")
    left = _rect(args["left"], case.id)
    right = _rect(args["right"], case.id)
    rc_expected = int32(result["rc"], "expected rc")
    x, y, width, height = [
        int32(value, "expected rectangle") for value in result["value"]
    ]
    return f"""  begin;
    dcl 1 a like URect;
    dcl 1 b like URect;
    dcl 1 out like URect;
    dcl rc fixed bin(31);
    dcl before fixed bin(31);
    before = failures;
    a.x = {left['x']}; a.y = {left['y']};
    a.width = {left['w']}; a.height = {left['h']};
    b.x = {right['x']}; b.y = {right['y']};
    b.width = {right['w']}; b.height = {right['h']};
    rc = URect_Intersected(addr(a), addr(b), addr(out));
    if rc ^= {rc_expected} | out.x ^= {x} | out.y ^= {y} |
       out.width ^= {width} | out.height ^= {height} then do;
      put skip list(
        'FAIL {case.id}: rectangle');
      put skip list('expected rc ', {rc_expected}, ' actual rc ', rc);
      put skip list('expected origin ', {x}, {y});
      put skip list('expected size ', {width}, {height});
      put skip list('actual origin ', out.x, out.y);
      put skip list('actual size ', out.width, out.height);
      failures = failures + 1;
    end;
    if failures = before then
      put skip list('PASS {case.id}');
  end;"""


HANDLERS: dict[str, Callable[[Case, dict[str, Any]], str]] = {
    "ustring.index_of": emit_index_of,
    "ustring.mid": emit_mid,
    "urect.contains": emit_contains,
    "urect.intersected": emit_intersected,
}


def emit_pli(case_file: CaseFile, golden: dict[str, Any]) -> str:
    validate_golden(golden, case_file)
    result_by_id = {item["id"]: item["result"] for item in golden["results"]}
    chunks = [
        " /* Generated Qt differential test. Do not edit. */",
        f" qt_diff_{case_file.domain}: procedure options(main);",
        " %xinclude utcore_ids;",
        " %xinclude utcore_api;",
        " %xinclude utcore_types;",
        "  dcl failures fixed bin(31) initial(0);",
        "  on error begin;",
        f"    put skip list('FAIL qt_diff_{case_file.domain}: condition');",
        "    stop;",
        "  end;",
    ]
    for case in case_file.cases:
        handler = HANDLERS.get(case.op)
        if handler is None:
            raise ValueError(f"no PL/I adapter for {case.op}")
        result = result_by_id[case.id]
        if not isinstance(result, dict):
            raise ValueError(f"result for {case.id} must be a typed object")
        chunks.append(handler(case, result).rstrip())
    chunks.extend([
        "  if failures = 0 then",
        f"    put skip list('PASS qt_diff_{case_file.domain}');",
        "  else",
        f"    put skip list('FAIL qt_diff_{case_file.domain}');",
        f" end qt_diff_{case_file.domain};",
        "",
    ])
    source = "\n".join(chunks)
    too_long = [line for line in source.splitlines() if len(line) > 72]
    if too_long:
        raise ValueError(f"generated PL/I exceeds column 72: {too_long[0]}")
    return source
