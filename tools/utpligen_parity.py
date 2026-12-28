#!/usr/bin/env python3
"""Split PL-I generator stdout into files and compare with Python output."""
import sys
import re
from pathlib import Path

SECTION_HEADERS = {
    'Type tags', 'Signal IDs', 'Enum values', 'Constants',
    'PAL event IDs',
    'Templates only: dcl 1 a based(p) like <template>;',
    'Callers only: do not include in the module that defines these procedures.',
}

def sort_struct_fields(line: str) -> str:
    """Sort the 2 FIELD ... clauses within a dcl 1 line alphabetically by field name."""
    if not line.startswith('dcl 1 '):
        return line
    parts = line.split(', 2 ')
    if len(parts) <= 1:
        return line
    header = parts[0]
    fields = []
    for p in parts[1:]:
        p = p.rstrip(';')
        field_name = p.split()[0] if p.split() else ''
        fields.append((field_name, '2 ' + p))
    fields.sort(key=lambda x: x[0])
    result = header
    for i, (_, field) in enumerate(fields):
        if i == len(fields) - 1:
            result += ', ' + field + ';'
        else:
            result += ', ' + field
    return result

def normalize(content: str) -> str:
    """Normalize whitespace, hashes, blank lines, section headers for comparison."""
    lines = content.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    # Rejoin statements (until ';') and block comments (until '*/') that were
    # word-wrapped to fit columns 2..72 by either generator.
    logical = []
    for line in lines:
        line = line.strip()
        if line == '':
            continue
        line = re.sub(r'[0-9a-f]{64}', 'HASH', line)
        if logical and not logical[-1].endswith(';') and not logical[-1].endswith('*/'):
            logical[-1] = logical[-1] + ' ' + line
        else:
            logical.append(line)
    joined = []
    for line in logical:
        if line.startswith('/*') and line.endswith('*/'):
            inner = ' '.join(line[2:-2].split())
            if inner in SECTION_HEADERS:
                continue
        joined.append(line)
    # Sort struct fields within dcl 1 lines
    joined = [sort_struct_fields(l) for l in joined]
    # Sort dcl lines to ignore ordering differences between generators
    dcl_lines = sorted([l for l in joined if l.startswith('dcl')])
    # Sort when(...) lines by return value (ignore the N which differs between generators)
    when_lines = sorted([re.sub(r'when\(\d+\)', 'when(N)', l) for l in joined if l.strip().startswith('when(')])
    other_lines = [l for l in joined if not l.startswith('dcl') and not l.strip().startswith('when(')]
    return '\n'.join(other_lines + when_lines + dcl_lines)

def split_pli_output(stdout_text: str) -> dict:
    """Split PL-I stdout into {relpath: content} using ===FILE: / ===END=== delimiters."""
    files = {}
    lines = stdout_text.split('\n')
    current_file = None
    current_content = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith('===FILE:') and stripped.endswith('==='):
            if current_file is not None:
                files[current_file] = '\n'.join(current_content)
            current_file = stripped[len('===FILE:'):-len('===')].strip().replace('\\', '/')
            current_content = []
        elif stripped == '===END===':
            if current_file is not None:
                files[current_file] = '\n'.join(current_content)
                current_file = None
                current_content = []
        elif current_file is not None:
            current_content.append(line)
    if current_file is not None:
        files[current_file] = '\n'.join(current_content)
    return files

def main():
    pli_stdout = Path(sys.argv[1]).read_text(encoding='utf-8')
    python_dir = Path(sys.argv[2])
    pli_files = split_pli_output(pli_stdout)
    errors = []
    checked = 0
    for relpath, pli_content in sorted(pli_files.items()):
        py_file = python_dir / relpath
        if not py_file.is_file():
            errors.append(f"MISSING in Python output: {relpath}")
            continue
        py_content = py_file.read_text(encoding='utf-8')
        checked += 1
        if normalize(pli_content) != normalize(py_content):
            errors.append(f"MISMATCH: {relpath}")
    for py_file in sorted(python_dir.rglob('*')):
        if py_file.is_file():
            relpath = str(py_file.relative_to(python_dir)).replace('\\', '/')
            if relpath not in pli_files and relpath != 'build/gen_manifest.json':
                errors.append(f"EXTRA in Python output: {relpath}")
    if errors:
        print(f"PARITY FAIL: {checked} files checked, {len(errors)} errors")
        for e in errors[:20]:
            print(f"  {e}")
        sys.exit(1)
    else:
        print(f"PARITY OK: {checked} file(s) match (normalized)")
        sys.exit(0)

if __name__ == "__main__":
    main()
