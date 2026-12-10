import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from c31_crop_split import crop_category  # noqa: E402


def test_crop_category():
    assert crop_category("A302") == "A302_pure"
    assert crop_category("A302/A302") == "A302_pure"
    assert crop_category("A303") == "A303_pure"
    assert crop_category(" a303 ") == "A303_pure"
    # Mixed codes stay in the main removal, not kept as rubber/palm.
    assert crop_category("A302/A401") == "other"
    assert crop_category("A303/A405") == "other"
    # Any A311 part is mangrove (LDD code table), shown on its own.
    assert crop_category("A311") == "A311_any"
    assert crop_category("A311/A302") == "A311_any"
    assert crop_category("F301") == "other"
    assert crop_category(None) == "other"
    assert crop_category("") == "other"
