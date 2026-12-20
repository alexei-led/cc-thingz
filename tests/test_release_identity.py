from __future__ import annotations

import json
from pathlib import Path

import pytest
from conftest import REPO_ROOT, _load

CHECKER = REPO_ROOT / "src/skills/releasing-code/scripts/release_notes.py"
notes = _load(str(CHECKER))
TAG = "v6.13.0"
ASSETS = ("example-legacy.tar.gz", "example-pi.tgz")


def _identity(name: str = TAG, **overrides: object) -> dict[str, object]:
    value: dict[str, object] = {
        "tagName": TAG,
        "name": name,
        "body": "Prior release notes.",
        "isDraft": False,
        "isPrerelease": False,
        "assets": [{"name": asset} for asset in ASSETS],
    }
    value.update(overrides)
    return value


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("isDraft", True, "draft"),
        ("isPrerelease", True, "prerelease"),
        ("isDraft", None, "draft"),
        ("isPrerelease", None, "prerelease"),
    ],
)
def test_release_identity_rejects_draft_and_prerelease_targets(
    field: str, value: object, message: str
) -> None:
    with pytest.raises(notes.ReleaseNotesError, match=message):
        notes.validate_release_identity(_identity(**{field: value}), TAG, ASSETS)


def test_repair_accepts_old_title_but_postflight_requires_corrected_title(
    tmp_path: Path,
) -> None:
    bundle = tmp_path / "agentbundle.json"
    bundle.write_text(
        json.dumps({"distribution": {"name": "example"}, "targets": ["pi", "legacy"]})
    )
    path = tmp_path / "release.json"
    path.write_text(json.dumps(_identity(name="Release 6.13.0")))
    args = [
        "check-release-identity",
        "--identity",
        str(path),
        "--tag",
        TAG,
        "--bundle",
        str(bundle),
    ]
    assert notes.main(args) == 0
    assert notes.main([*args, "--title", TAG]) != 0

    path.write_text(json.dumps(_identity()))
    assert notes.main([*args, "--title", TAG]) == 0


def test_release_identity_rejects_asset_set_drift() -> None:
    with pytest.raises(notes.ReleaseNotesError, match="assets do not match"):
        notes.validate_release_identity(
            _identity(assets=[{"name": ASSETS[0]}]), TAG, ASSETS
        )
