"""Versioned hash schemes for reviewed source text versus raw artifact bytes.

Two schemes, never mixed:

* ``source-text-lf-sha256-v1`` -- for reviewed *text* (Python sources, reviewed
  JSON registries). The only normalisation is CRLF -> LF, so the same reviewed
  text checked out on Windows (CRLF) or Linux (LF) has one identity. Nothing else
  is touched: no whitespace stripping, no comment removal, no AST rewriting, no
  BOM removal. A lone CR, a NUL byte or invalid UTF-8 is rejected instead of
  being normalised, so a change in logic, constants or calls still changes the
  hash.
* ``raw-bytes-sha256`` -- for artifacts (ZIP, Shapefile, GeoTIFF, fixtures,
  uploaded files, SQL migrations, ledger values). Every byte counts.

``python-ast-subset-sha256-v1`` binds only the named module-level functions and
constants (or the ``from x import`` that binds a used helper) of a Python source
(method legacy-v2 onwards): each named statement is
serialised from its AST without positions, with a function's leading docstring
removed, so comments, blank lines, formatting and unrelated functions do not
change the hash while any change to a bound constant or function body does. A
name must be bound exactly once at module level and never declared ``global``.

``raw-crlf-sha256-v0`` names the historical identities that were reviewed on a
Windows CRLF checkout before this scheme existed. They are kept unchanged (they
are bound in applied migrations 035/044 and in old manifests/results) and are
only ever *derived* from the reviewed LF text by ``legacy_crlf_sha256``; they are
never computed from file bytes and never reinterpreted as the new scheme.
"""
from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

SOURCE_TEXT_SCHEME = 'source-text-lf-sha256-v1'
RAW_BYTES_SCHEME = 'raw-bytes-sha256'
LEGACY_CRLF_SCHEME = 'raw-crlf-sha256-v0'
PYTHON_AST_SUBSET_SCHEME = 'python-ast-subset-sha256-v1'
SCHEMES = (SOURCE_TEXT_SCHEME, RAW_BYTES_SCHEME, LEGACY_CRLF_SCHEME, PYTHON_AST_SUBSET_SCHEME)
MAX_SOURCE_BYTES = 2_000_000


class SourceIntegrityError(ValueError):
    """Fixed public code only."""


def _require(condition, code):
    if not condition:
        raise SourceIntegrityError(code)


def canonical_source_text(raw: bytes) -> bytes:
    """Return reviewed text with CRLF line endings rewritten to LF, and nothing else."""
    _require(isinstance(raw, (bytes, bytearray)) and len(raw) <= MAX_SOURCE_BYTES, 'SOURCE_TEXT_INVALID')
    raw = bytes(raw)
    _require(b'\x00' not in raw, 'SOURCE_TEXT_INVALID')
    try:
        raw.decode('utf-8', errors='strict')
    except UnicodeDecodeError:
        raise SourceIntegrityError('SOURCE_TEXT_INVALID') from None
    text = raw.replace(b'\r\n', b'\n')
    # Old Mac line endings or stray CRs are not a platform checkout difference.
    _require(b'\r' not in text, 'SOURCE_TEXT_INVALID')
    return text


def source_text_sha256(raw: bytes) -> str:
    return hashlib.sha256(canonical_source_text(raw)).hexdigest()


def raw_sha256(raw: bytes) -> str:
    _require(isinstance(raw, (bytes, bytearray)), 'ARTIFACT_INVALID')
    return hashlib.sha256(bytes(raw)).hexdigest()


def legacy_crlf_sha256(raw: bytes) -> str:
    """Historical v0 identity of the same reviewed text (Windows CRLF checkout)."""
    return hashlib.sha256(canonical_source_text(raw).replace(b'\n', b'\r\n')).hexdigest()


def _canonical_node(value):
    """Position-free, Python-version-stable form of an AST value.

    Like ``ast.dump(include_attributes=False)``, but fields that are None or an
    empty list are left out, so fields added by newer Python versions with empty
    defaults (for example ``type_params``) do not change the result.
    """
    if isinstance(value, ast.AST):
        out = [type(value).__name__]
        for name in value._fields:
            item = getattr(value, name, None)
            if item is None or (isinstance(item, list) and not item):
                continue
            out.append([name, _canonical_node(item)])
        return out
    if isinstance(value, list):
        return [_canonical_node(item) for item in value]
    _require(isinstance(value, (str, bytes, bool, int, float, complex)) or value is Ellipsis, 'SOURCE_AST_INVALID')
    return [type(value).__name__, repr(value)]


def _bound_names(statement):
    if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return [statement.name]
    if isinstance(statement, (ast.Import, ast.ImportFrom)):
        return [(a.asname or a.name).split('.')[0] for a in statement.names]
    targets = (statement.targets if isinstance(statement, ast.Assign)
               else [statement.target] if isinstance(statement, (ast.AnnAssign, ast.AugAssign)) else [])
    return [n.id for t in targets for n in ast.walk(t) if isinstance(n, ast.Name)]


def ast_subset_sha256(raw: bytes, names) -> str:
    """Hash of exactly the named module-level statements of a Python source."""
    names = tuple(names)
    _require(names and len(set(names)) == len(names) and all(isinstance(n, str) for n in names), 'SOURCE_AST_INVALID')
    try:
        tree = ast.parse(canonical_source_text(raw).decode('utf-8-sig'))
    except SyntaxError:
        raise SourceIntegrityError('SOURCE_AST_INVALID') from None
    found = {}
    for statement in tree.body:
        for name in _bound_names(statement):
            if name in names:
                _require(name not in found, 'SOURCE_AST_INVALID')  # bound exactly once
                found[name] = statement
    _require(set(found) == set(names), 'SOURCE_AST_INVALID')
    _require(not any(isinstance(n, ast.Global) and set(n.names) & set(names) for n in ast.walk(tree)),
             'SOURCE_AST_INVALID')
    nodes = []
    for name in names:
        statement = found[name]
        # A pinned import binds where a used helper comes from (no local redefinition).
        _require(isinstance(statement, (ast.FunctionDef, ast.Assign, ast.ImportFrom)), 'SOURCE_AST_INVALID')
        if isinstance(statement, ast.FunctionDef):
            body = statement.body
            if (body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant)
                    and isinstance(body[0].value.value, str)):
                statement = ast.FunctionDef(**{**{f: getattr(statement, f, None) for f in statement._fields},
                                               'body': body[1:] or [ast.Pass()]})
        nodes.append([name, _canonical_node(statement)])
    payload = json.dumps({'scheme': PYTHON_AST_SUBSET_SCHEME, 'nodes': nodes},
                         sort_keys=True, separators=(',', ':'), ensure_ascii=True)
    return hashlib.sha256(payload.encode('ascii')).hexdigest()


def digest(raw: bytes, scheme: str) -> str:
    if scheme == SOURCE_TEXT_SCHEME:
        return source_text_sha256(raw)
    if scheme == RAW_BYTES_SCHEME:
        return raw_sha256(raw)
    if scheme == LEGACY_CRLF_SCHEME:
        return legacy_crlf_sha256(raw)
    raise SourceIntegrityError('HASH_SCHEME_UNKNOWN')


def read_regular_file(path: Path, *, limit: int = MAX_SOURCE_BYTES) -> bytes:
    path = Path(path)
    _require(path.is_file() and not path.is_symlink(), 'SOURCE_UNAVAILABLE')
    raw = path.read_bytes()
    _require(len(raw) <= limit, 'SOURCE_TEXT_INVALID')
    return raw


def verify(raw: bytes, expected: str, scheme: str) -> bool:
    """True only for an exact match under the *declared* scheme (no fallback)."""
    try:
        return digest(raw, scheme) == expected
    except SourceIntegrityError:
        return False
