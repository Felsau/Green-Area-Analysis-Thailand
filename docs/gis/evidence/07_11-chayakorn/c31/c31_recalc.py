"""Step 3: Recalculate canopy percentage after removing economic plantation / tree-crop area.

Reads `c31-canopy-77.csv` and `c31-ldd-breakdown.csv`:
- Main variant: removes `A3_total + A4` tree area from the numerator only.
- Second variant: removes `A3_total + A4 + F5 + F6` tree area from the numerator only.
- Denominator (`province_m2`) is unchanged.
- Outputs `c31-recalc.csv` with `canopy_pct`, `pct_main`, `pct_second`, and `crosses_30` flags.

Note: Console output uses ASCII only (Windows cp874 compatibility).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

DEFAULT_CANOPY77 = Path(r"<gis-w6-work>\c31\c31-canopy-77.csv")
DEFAULT_BREAKDOWN = Path(r"<gis-w6-work>\c31\c31-ldd-breakdown.csv")
DEFAULT_OUTPUT = Path(r"<gis-w6-work>\c31\c31-recalc.csv")

TARGET_PCT = 30.0

# Explicit alias table if province names in breakdown use short forms
PROVINCE_ALIASES: dict[str, str] = {
    "Bangkok": "Bangkok Metropolis",
}

OUTPUT_COLUMNS = [
    "province",
    "ldd_year",
    "province_m2",
    "canopy_m2",
    "canopy_pct",
    "removed_main_m2",
    "canopy_m2_main",
    "pct_main",
    "removed_second_m2",
    "canopy_m2_second",
    "pct_second",
    "crosses_30_main",
    "crosses_30_second",
    "crosses_30",
]


def _resolve_canopy_row(
    province: str, canopy_by_name: dict[str, pd.Series]
) -> pd.Series | None:
    if province in canopy_by_name:
        return canopy_by_name[province]
    alias = PROVINCE_ALIASES.get(province)
    if alias and alias in canopy_by_name:
        return canopy_by_name[alias]
    return None


def recalculate(
    canopy77_path: Path,
    breakdown_path: Path,
    output_path: Path,
) -> pd.DataFrame:
    """Recalculate canopy share for all provinces present in breakdown CSV."""
    canopy_df = pd.read_csv(canopy77_path, encoding="utf-8-sig")
    breakdown_df = pd.read_csv(breakdown_path, encoding="utf-8-sig")

    if breakdown_df.empty:
        raise ValueError(f"No rows found in {breakdown_path}")

    canopy_by_name = {
        str(row["province"]): row for _, row in canopy_df.iterrows()
    }

    unmatched: list[str] = []
    matched_pairs: list[tuple[pd.Series, pd.Series]] = []
    for _, brow in breakdown_df.iterrows():
        prov = str(brow["province"])
        crow = _resolve_canopy_row(prov, canopy_by_name)
        if crow is None:
            unmatched.append(prov)
        else:
            matched_pairs.append((brow, crow))

    if unmatched:
        raise ValueError(
            "Unmatched province names in c31-ldd-breakdown.csv: "
            + ", ".join(unmatched)
        )

    out_rows: list[dict[str, object]] = []
    for brow, crow in matched_pairs:
        province = str(crow["province"])
        province_m2 = float(crow["province_m2"])
        if province_m2 <= 0:
            raise ValueError(f"Invalid province_m2 ({province_m2}) for {province}")

        canopy_m2 = float(crow["canopy_m2"])
        canopy_pct = round(float(crow["canopy_pct"]), 1)

        a3_total_m2 = float(brow["A3_total_m2"])
        a4_m2 = float(brow["A4_m2"])
        f5_m2 = float(brow["F5_m2"])
        f6_m2 = float(brow["F6_m2"])

        removed_main_m2 = a3_total_m2 + a4_m2
        removed_second_m2 = removed_main_m2 + f5_m2 + f6_m2

        canopy_m2_main = max(0.0, canopy_m2 - removed_main_m2)
        canopy_m2_second = max(0.0, canopy_m2 - removed_second_m2)

        pct_main = round((canopy_m2_main / province_m2) * 100.0, 1)
        pct_second = round((canopy_m2_second / province_m2) * 100.0, 1)

        crosses_30_main = (canopy_pct >= TARGET_PCT) and (pct_main < TARGET_PCT)
        crosses_30_second = (canopy_pct >= TARGET_PCT) and (pct_second < TARGET_PCT)
        crosses_30 = crosses_30_main or crosses_30_second

        out_rows.append(
            {
                "province": province,
                "ldd_year": int(brow["ldd_year"]),
                "province_m2": round(province_m2, 2),
                "canopy_m2": round(canopy_m2, 2),
                "canopy_pct": canopy_pct,
                "removed_main_m2": round(removed_main_m2, 2),
                "canopy_m2_main": round(canopy_m2_main, 2),
                "pct_main": pct_main,
                "removed_second_m2": round(removed_second_m2, 2),
                "canopy_m2_second": round(canopy_m2_second, 2),
                "pct_second": pct_second,
                "crosses_30_main": crosses_30_main,
                "crosses_30_second": crosses_30_second,
                "crosses_30": crosses_30,
            }
        )

    out_df = pd.DataFrame(out_rows, columns=OUTPUT_COLUMNS)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(output_path, index=False, encoding="utf-8-sig")
    print(f"Wrote {len(out_df)} rows to {output_path}")
    return out_df


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Recalculate canopy share after excluding economic plantations / tree crops."
    )
    parser.add_argument(
        "--canopy77",
        type=Path,
        default=DEFAULT_CANOPY77,
        help=f"Input c31-canopy-77.csv (default: {DEFAULT_CANOPY77}).",
    )
    parser.add_argument(
        "--breakdown",
        type=Path,
        default=DEFAULT_BREAKDOWN,
        help=f"Input c31-ldd-breakdown.csv (default: {DEFAULT_BREAKDOWN}).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"Output c31-recalc.csv (default: {DEFAULT_OUTPUT}).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        recalculate(args.canopy77, args.breakdown, args.output)
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
