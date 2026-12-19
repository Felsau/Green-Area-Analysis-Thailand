"""Default year = the latest full calendar year, not the current one.

The user test runs 5-7 Jan 2027. With the calendar year as default every screen would
open on 2027, which has only a few days of imagery, and the ranking would be empty.
run: cd green-area-backend && pytest tests/test_default_year.py -v
"""
from datetime import datetime as real_datetime

import dependencies
import main


class _Jan5_2027(real_datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2027, 1, 5, 9, 0, 0, tzinfo=tz)


def test_default_year_is_previous_calendar_year(monkeypatch):
    monkeypatch.setattr(dependencies, "datetime", _Jan5_2027)
    assert dependencies.latest_full_year() == 2026
    assert dependencies.resolve_year(None) == 2026
    assert dependencies.resolve_year(2027) == 2027      # the current year is still allowed


def test_map_colours_ignore_the_unfinished_year(monkeypatch):
    monkeypatch.setattr(dependencies, "datetime", _Jan5_2027)
    monkeypatch.setattr(main, "latest_full_year", dependencies.latest_full_year)
    seen = {}

    class Q:
        def table(self, _t): return self
        def select(self, *_a): return self
        @property
        def not_(self): return self
        def is_(self, *_a): return self
        def lte(self, col, v):
            seen[col] = v
            return self
        def order(self, *_a, **_k): return self
        def execute(self):
            return type("R", (), {"data": [{"province": "Nan", "year": 2026, "ndvi_mean": 0.6}]})()

    monkeypatch.setattr(main, "supa_call", lambda fn, **kw: fn(Q()))
    assert main.get_latest_ndvi_cache() == {"count": 1, "data": {"Nan": 0.6}}
    assert seen == {"year": 2026}
