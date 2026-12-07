"""Check built archives for required files and local development contamination."""

from __future__ import annotations

import argparse
import ast
import re
import stat
import tarfile
import zipfile
from pathlib import Path, PurePosixPath, PureWindowsPath


def _expected_version() -> str:
    source = Path(__file__).resolve().parents[1] / "src/contribution_city/_version.py"
    for node in ast.parse(source.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "__version__" for target in node.targets
        ):
            version = ast.literal_eval(node.value)
            if isinstance(version, str) and version:
                return version
    raise ValueError(f"No literal __version__ found in {source}")


def _check_member_names(names: list[str]) -> None:
    seen = set()
    for name in names:
        normalized = name.replace("\\", "/")
        path = PurePosixPath(normalized)
        if (
            not normalized
            or path.is_absolute()
            or PureWindowsPath(name).drive
            or ".." in path.parts
        ):
            raise ValueError(f"Unsafe archive member path: {name!r}")
        canonical = str(path)
        if canonical in seen:
            raise ValueError(f"Duplicate archive member path: {name!r}")
        seen.add(canonical)


FORBIDDEN_PARTS = {
    ".git",
    ".idea",
    ".venv",
    ".vscode",
    "appdata",
    "browser",
    "browser profiles",
    "build",
    "cache",
    "caches",
    "chrome",
    "chromium",
    "code cache",
    "crashpad",
    "dist",
    "env",
    "firefox",
    "gpucache",
    "mozilla",
    "node_modules",
    "pypi-test",
    "profiles",
    "scratch",
    "site-packages",
    "venv",
    "__pycache__",
}
FORBIDDEN_FILENAMES = {
    "claude.md",
    "cookies",
    "cookies.sqlite",
    "cookies.sqlite-journal",
    "current_state.md",
    "development_history.md",
    "history",
    "implementation_summary.md",
    "login data",
    "local state",
    "next_steps.md",
    "places.sqlite",
    "preferences",
    "pyvenv.cfg",
    "session_handoff.md",
    "web data",
    "web data-journal",
}
FORBIDDEN_SUFFIXES = (".dll", ".exe", ".log", ".pyd", ".pyc", ".tar.gz", ".whl", ".zip")
SENSITIVE_NAME = re.compile(
    r"(^\.env($|\.)|credential|personal|private|(^|[-_.])secret|(^|[-_.])token|"
    r"id_rsa|id_ed25519|^temp|^tmp)",
    re.I,
)

WHEEL_REQUIRED = {
    "contribution_city/__init__.py",
    "contribution_city/_version.py",
    "contribution_city/renderer/styles/pixel_art.py",
}
SDIST_REQUIRED = {
    "src/contribution_city/__init__.py",
    "src/contribution_city/_version.py",
    "src/contribution_city/renderer/styles/pixel_art.py",
    "pyproject.toml",
    "README.md",
    "LICENSE",
    "CHANGELOG.md",
    "action.yml",
    "tests/test_illustration_styles.py",
    "tests/data/v110/reference.json",
    "examples/config/pixel-art.yaml",
    "examples/sample-contributions.json",
    "docs/illustration-styles.md",
    "docs/specs/illustration-styles.md",
    "docs/visual-testing.md",
    "previews/manifest.json",
    ".github/workflows/tests.yml",
}
SDIST_ROOT_FILES = {
    ".gitignore",
    "README.md",
    "LICENSE",
    "CHANGELOG.md",
    "action.yml",
    "pyproject.toml",
    "PKG-INFO",
}
SDIST_ROOT_DIRS = {".github", "docs", "examples", "previews", "src", "tests"}
REVIEWED_JSON = {
    "docs/gallery/manifest.json",
    "examples/sample-contributions.json",
    "previews/manifest.json",
    "tests/data/v110/reference.json",
    "tests/visual/baselines/index.json",
}
REVIEWED_PNG = {
    "docs/gallery/contact-sheet.png",
    "docs/gallery/new-in-1.2.png",
    "docs/preview-compact.png",
    "docs/preview-navy-cyan.png",
    "docs/preview-profile-dark.png",
    "docs/preview-profile-light.png",
}


def _forbidden_reason(member: str) -> str | None:
    normalized = member.replace("\\", "/")
    path = PurePosixPath(normalized)
    if path.is_absolute() or PureWindowsPath(member).drive or ".." in path.parts:
        return "unsafe archive path"
    parts = [part.casefold() for part in path.parts]
    if any(part in FORBIDDEN_PARTS for part in parts):
        return "development, cache, or browser-profile path"
    if parts[:3] in (["docs", "gallery", "png"], ["docs", "gallery", "svg"]):
        return "generated gallery output"

    name = path.name.casefold()
    if name in FORBIDDEN_FILENAMES:
        return "browser or virtual-environment data file"
    if name.endswith(FORBIDDEN_SUFFIXES):
        return "executable, cache, log, or temporary archive"
    if SENSITIVE_NAME.search(path.name):
        return "credential or secret-like filename"
    if any(part in {"personal", "private", "credentials", "secrets"} for part in parts):
        return "personal or secret data path"
    if name.endswith((".csv", ".tsv", ".html", ".htm", ".sqlite", ".sqlite3", ".db")):
        return "temporary document or browser database"
    if name.endswith(".json") and normalized not in REVIEWED_JSON:
        return "unreviewed JSON data file"
    if name.endswith(".png") and not (
        normalized in REVIEWED_PNG or normalized.startswith("tests/visual/baselines/")
    ):
        return "unreviewed or temporary image file"
    if (
        name.endswith(".svg")
        and normalized
        not in {
            "tests/snapshots/tiny_default.svg",
        }
        and not normalized.startswith("previews/")
    ):
        return "unreviewed or temporary SVG file"
    return None


def _check_wheel(path: str) -> None:
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        _check_member_names([entry.filename for entry in entries])
        for entry in entries:
            if stat.S_ISLNK(entry.external_attr >> 16):
                raise ValueError(f"Symbolic link in wheel: {entry.filename}")
        members = sorted(entry.filename for entry in entries if not entry.is_dir())
    info_dir = f"contribution_city-{_expected_version()}.dist-info"
    info_prefix = f"{info_dir}/"
    required = WHEEL_REQUIRED | {
        f"{info_prefix}METADATA",
        f"{info_prefix}WHEEL",
        f"{info_prefix}entry_points.txt",
    }
    missing = sorted(required - set(members))
    allowed_roots = {"contribution_city", info_dir}
    unexpected_roots = sorted({PurePosixPath(name).parts[0] for name in members} - allowed_roots)
    forbidden = [(name, _forbidden_reason(name)) for name in members if _forbidden_reason(name)]
    if missing or unexpected_roots or forbidden:
        raise ValueError(
            f"Wheel validation failed: missing={missing}, unexpected roots={unexpected_roots}, "
            f"forbidden={forbidden}"
        )
    print(f"{path}: {len(members)} members; required files present; forbidden members: 0")


def _check_sdist(path: str) -> None:
    with tarfile.open(path, "r:gz") as archive:
        entries = archive.getmembers()
        _check_member_names([entry.name for entry in entries])
        for entry in entries:
            if not (entry.isfile() or entry.isdir()):
                raise ValueError(f"Unsupported source archive member type: {entry.name}")
        names = sorted(entry.name.rstrip("/") for entry in entries)
    roots = {PurePosixPath(name).parts[0] for name in names if name}
    if len(roots) != 1:
        raise ValueError(f"Source archive must have one top-level directory; found {sorted(roots)}")
    root = roots.pop()
    if root != f"contribution_city-{_expected_version()}":
        raise ValueError(f"Unexpected source archive root: {root}")
    members = sorted(name[len(root) + 1 :] for name in names if name.startswith(root + "/"))
    missing = sorted(SDIST_REQUIRED - set(members))
    allowed_roots = SDIST_ROOT_DIRS | SDIST_ROOT_FILES
    unexpected_roots = sorted(
        {
            PurePosixPath(name).parts[0]
            for name in members
            if name and PurePosixPath(name).parts[0] not in allowed_roots
        }
    )
    forbidden = [(name, _forbidden_reason(name)) for name in members if _forbidden_reason(name)]
    if missing or unexpected_roots or forbidden:
        raise ValueError(
            f"Source archive validation failed: missing={missing}, "
            f"unexpected roots={unexpected_roots}, forbidden={forbidden}"
        )
    print(f"{path}: {len(members)} members; required files present; forbidden members: 0")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    version = _expected_version()
    parser.add_argument("wheel", help=f"path to the {version} wheel")
    parser.add_argument("sdist", help=f"path to the {version} source distribution")
    args = parser.parse_args()
    if not args.wheel.endswith(".whl") or not args.sdist.endswith(".tar.gz"):
        parser.error("provide a wheel first and a .tar.gz source distribution second")
    _check_wheel(args.wheel)
    _check_sdist(args.sdist)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
