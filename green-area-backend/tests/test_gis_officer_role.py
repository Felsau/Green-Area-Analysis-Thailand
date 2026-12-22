"""Migration 058 text checks (C36): GIS rights come from profiles.role.

These read the SQL file only. What the migration does to a database is proved on the local T0 by
dev/gis_local/upload_058_local.py probe (upload_058_lifecycle.sql, upload_058_way_back.sql).
"""
import hashlib
from pathlib import Path
import re

from routers import admin

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
PATH = MIGRATIONS / "058_gis_officer_role.sql"
# Compared as LF text, so a CRLF checkout gives the same result as CI.
SQL = PATH.read_text(encoding="utf-8").replace("\r\n", "\n")
CODE = "\n".join(line for line in SQL.split("\n") if not line.startswith("--"))


def function(name):
    found = re.findall(r"CREATE (?:OR REPLACE )?FUNCTION " + re.escape(name) + r"\(.*?\$f\$(.*?)\$f\$;", CODE, re.S)
    assert len(found) == 1, name
    return found[0]


def test_058_accepts_exactly_the_roles_the_admin_page_offers():
    check = re.search(r"ADD CONSTRAINT profiles_role_check CHECK \(role IN \((.*?)\)\)", CODE).group(1)
    assert tuple(re.findall(r"'([a-z_]+)'", check)) == admin.ROLES
    assert tuple(admin.ROLE_LABELS) == admin.ROLES


def test_058_requires_the_exact_057_file():
    previous = (MIGRATIONS / "057_gis_ldd_outside_set.sql").read_bytes().replace(b"\r\n", b"\n")
    assert f"version=57 AND sha256='{hashlib.sha256(previous).hexdigest()}'" in CODE


def test_rights_are_read_from_the_role_and_never_from_the_officers_table():
    for name in ("gis.authorize", "gis.read", "gis.command"):
        assert "gis.officers" not in function(name), name
    assert "r NOT IN ('gis_officer','admin') OR (p_admin AND r<>'admin')" in function("gis.authorize")
    assert "grant_officer" not in function("gis.read")


def test_officers_are_moved_before_the_rule_changes_and_nobody_else_is():
    move = "UPDATE public.profiles p SET role='gis_officer' FROM pg_temp.u058_officers o WHERE p.id=o.user_id AND p.role='user';"
    assert CODE.index(move) < CODE.index("FUNCTION gis.authorize(")
    assert CODE.count("UPDATE public.profiles") == 1
    assert "GIS_OFFICER_MOVE_INCOMPLETE" in CODE and "'officer.migrated_to_role'" in CODE


def test_058_never_ends_the_transaction_or_drops_the_way_back():
    # The operator owns BEGIN/COMMIT, so a failure rolls the whole step back.
    assert not re.search(r"(?m)^\s*(BEGIN|COMMIT|ROLLBACK)\s*;", CODE)
    assert "DROP TABLE" not in CODE and "DELETE FROM" not in CODE
