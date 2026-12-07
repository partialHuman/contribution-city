"""Archive safety checks use raw members, before any path normalization."""

import io
import runpy
import tarfile
from pathlib import Path

import pytest

VERIFIER = runpy.run_path(
    str(Path(__file__).resolve().parents[1] / "scripts/verify_distributions.py")
)


@pytest.mark.parametrize(
    "names",
    [
        ["/absolute"],
        [r"C:\absolute"],
        ["C:relative"],
        [r"\\server\share\file"],
        ["../outside"],
        ["root/../outside"],
        ["root/file", "root/file"],
        ["root/file", "root/./file"],
        ["root/file", r"root\file"],
    ],
)
def test_unsafe_or_duplicate_names_are_rejected(names):
    with pytest.raises(ValueError):
        VERIFIER["_check_member_names"](names)


@pytest.mark.parametrize("kind", [tarfile.SYMTYPE, tarfile.LNKTYPE])
def test_source_archive_links_are_rejected(tmp_path, kind):
    path = tmp_path / "linked.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        entry = tarfile.TarInfo("root/link")
        entry.type = kind
        entry.linkname = "target"
        archive.addfile(entry, io.BytesIO())
    with pytest.raises(ValueError, match="Unsupported source archive member type"):
        VERIFIER["_check_sdist"](str(path))
