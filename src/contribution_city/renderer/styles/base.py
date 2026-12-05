"""The illustration-style registry and the rules for combining a style with other settings.

This module imports nothing from the renderer except the layout names, so ``renderer.svg`` can use
it without an import cycle.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field
from typing import Any

from contribution_city.renderer.layouts import LAYOUT_NAMES

DEFAULT_STYLE = "isometric"

# Defaults of the isometric-only settings. A value equal to the default is "not set".
_DEFAULT_TILE = (18.0, 9.0)


@dataclass(frozen=True)
class StyleSpec:
    """One illustration style and what it supports."""

    name: str
    description: str
    # Dotted module with a ``render(renderer, dataset) -> str`` function (None = CityRenderer)
    module: str | None
    layouts: tuple[str, ...]
    # Isometric-only settings (camera, tile size, solid boxes, light/dark pair) are rejected
    # for every style that does not use the isometric projection.
    isometric_only_options: bool
    # Layouts that work but come with a warning (layout -> message)
    layout_warnings: dict[str, str] = field(default_factory=dict)


STYLE_SPECS: dict[str, StyleSpec] = {
    "isometric": StyleSpec(
        name="isometric",
        description="Isometric 3D skyline (the original renderer; default)",
        module=None,
        layouts=tuple(LAYOUT_NAMES),
        isometric_only_options=False,
    ),
    "pixel-art": StyleSpec(
        name="pixel-art",
        description="Retro pixel-art scene: dithered sky, mountains, bridge, bushes",
        module="contribution_city.renderer.styles.pixel_art",
        layouts=("calendar", "compact", "dense-grid", "downtown"),
        isometric_only_options=True,
    ),
}

STYLE_NAMES: tuple[str, ...] = tuple(STYLE_SPECS)

# Styles that are designed but not part of this release (they get a precise error message)
PLANNED_STYLES: tuple[str, ...] = (
    "architectural-sketch",
    "minimal-line-art",
    "reflective-skyline",
    "detailed-architecture",
)


def _get(cfg: Any, name: str, default: Any = None) -> Any:
    return getattr(cfg, name, default)


def validate_style(cfg: Any) -> list[str]:
    """Check ``cfg.illustration_style`` and its combination with the other settings.

    Raises ``ValueError`` with a readable message for an unknown style or an unsupported
    combination, and returns warnings (strings) for combinations that work with a caveat.
    Nothing is silently ignored: a setting that a style cannot honour is either rejected here or
    listed as "not used" in the style's documentation (``docs/illustration-styles.md``).
    """
    name = _get(cfg, "illustration_style", DEFAULT_STYLE)
    if name not in STYLE_SPECS:
        if name in PLANNED_STYLES:
            raise ValueError(
                f"illustration_style '{name}' is planned but not available in this release. "
                f"Available: {', '.join(STYLE_NAMES)}"
            )
        raise ValueError(
            f"Unknown illustration_style '{name}'. Choose from: {', '.join(STYLE_NAMES)}"
        )
    spec = STYLE_SPECS[name]
    if name == DEFAULT_STYLE:
        return []

    layout = str(_get(cfg, "layout", "calendar")).lower()
    if layout not in spec.layouts:
        raise ValueError(
            f"illustration_style '{name}' does not support layout '{layout}'. "
            f"Supported layouts: {', '.join(spec.layouts)}."
        )

    if spec.isometric_only_options:
        view_angle = _get(cfg, "view_angle")
        if view_angle not in (None, "isometric"):  # 'isometric' is the neutral default
            raise ValueError(
                f"view_angle '{view_angle}' is only supported with illustration_style "
                f"'{DEFAULT_STYLE}' (got '{name}')."
            )
        if _get(cfg, "view_elevation") is not None:
            raise ValueError(
                f"view_elevation is only supported with illustration_style "
                f"'{DEFAULT_STYLE}' (got '{name}')."
            )
        tile = (
            _get(cfg, "tile_width", _DEFAULT_TILE[0]),
            _get(cfg, "tile_height", _DEFAULT_TILE[1]),
        )
        if tuple(float(t) for t in tile) != _DEFAULT_TILE:
            raise ValueError(
                f"tile_width and tile_height are only supported with illustration_style "
                f"'{DEFAULT_STYLE}' (got '{name}')."
            )
        if _get(cfg, "building_style", "detailed") != "detailed":
            raise ValueError(
                f"building_style '{_get(cfg, 'building_style')}' is only supported with "
                f"illustration_style '{DEFAULT_STYLE}' (got '{name}'); use show_windows to hide "
                "windows."
            )
        if _get(cfg, "appearance", "fixed") != "fixed":
            raise ValueError(
                f"appearance '{_get(cfg, 'appearance')}' is only supported with "
                f"illustration_style '{DEFAULT_STYLE}' (got '{name}')."
            )

    if name == "pixel-art" and _get(cfg, "pixel_art", True) is False:
        raise ValueError(
            "pixel_art=False (smooth edges) cannot be combined with illustration_style "
            "'pixel-art', which always uses crisp pixel edges."
        )

    notes: list[str] = []
    if layout in spec.layout_warnings:
        notes.append(
            f"illustration_style '{name}' with layout '{layout}': {spec.layout_warnings[layout]}"
        )
    return notes


def warn_style(cfg: Any, stacklevel: int = 3) -> None:
    """Run :func:`validate_style` and emit its warnings as ``UserWarning``."""
    for note in validate_style(cfg):
        warnings.warn(note, UserWarning, stacklevel=stacklevel)
