"""Illustration styles: how buildings, scenery and outlines are drawn.

A style is independent of the theme (colours), the layout (where each day goes), the height
settings and the viewing angle. ``isometric`` is the original renderer; every other style is a
separate rendering layer that reuses the same dataset, layout placement, height maths and themes.
"""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING

from contribution_city.renderer.styles.base import (
    DEFAULT_STYLE,
    PLANNED_STYLES,
    STYLE_NAMES,
    STYLE_SPECS,
    StyleSpec,
    validate_style,
)

if TYPE_CHECKING:  # pragma: no cover
    from contribution_city.models import ContributionDataSet
    from contribution_city.renderer.svg import CityRenderer

__all__ = [
    "DEFAULT_STYLE",
    "PLANNED_STYLES",
    "STYLE_NAMES",
    "STYLE_SPECS",
    "StyleSpec",
    "render_styled",
    "validate_style",
]


def render_styled(renderer: CityRenderer, dataset: ContributionDataSet) -> str:
    """Render ``dataset`` with the (non-isometric) style configured on ``renderer``."""
    spec = STYLE_SPECS[renderer.config.illustration_style]
    if spec.module is None:  # pragma: no cover - isometric never reaches this function
        raise ValueError("The 'isometric' style is rendered by CityRenderer itself")
    module = import_module(spec.module)
    return module.render(renderer, dataset)
