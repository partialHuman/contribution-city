# Illustration styles

An **illustration style** decides *how* a city is drawn: the geometry of the buildings, the
scenery around them, the outlines and the projection. It is one of five independent settings:

| Setting | Question it answers | Options |
|---|---|---|
| Theme | Which colours? | `theme`, `appearance` |
| Layout | Where does each day go? | `layout` |
| Height configuration | How tall is a busy day? | `height_preset`, `height_mode`, `building_scale`, `min_building_height`, `max_building_height` |
| Viewing angle | From where is the isometric city seen? | `view_angle`, `view_elevation` |
| **Illustration style** | **How are buildings and scenery drawn?** | `illustration_style`, `show_scenery` |

A style never redefines the other four. It consumes them: the same dataset, the same layout
placement, the same height maths (`standard`/`tall`/`custom` presets and the `power`, `linear`,
`sqrt`, `log` modes) and the same themes. A style may *restrict* them; every restriction is an
explicit error with a message that says what to use instead, never a silent ignore.

## Choosing a style

| Interface | Name | Default |
|---|---|---|
| CLI | `--illustration-style {isometric,pixel-art}` (and `--no-scenery`) | `isometric` |
| YAML | top-level `illustration_style` (and `city.show_scenery`) | `isometric` |
| Action | inputs `illustration-style` and `scenery` | `isometric`, `true` |
| Python | `RenderConfig(illustration_style=..., show_scenery=...)` | `"isometric"`, `True` |

`isometric` is the original renderer and is unchanged: for every existing setting, the output is
byte-for-byte what 1.3.0 produced.

```python
from contribution_city.models import ContributionDataSet
from contribution_city.renderer import CityRenderer, RenderConfig

data = ContributionDataSet.from_file("examples/sample-contributions.json")
svg = CityRenderer(RenderConfig(illustration_style="pixel-art", theme="sunset-neon")).render(data)
```

## `pixel-art`

A retro pixel-art scene: a dithered sky with a sun, two mountain ridges, water, a suspension bridge
that ends in a mountain, bushes, a road, and the city drawn as outlined blocks with lit windows.

### How contribution data shapes it

| Data | What it decides |
|---|---|
| A day with contributions | One building, at the position the **layout** gives it |
| The count | Its height (through the height preset and mode), and the share of lit windows (18 % plus 4 % per contribution, at most 78 %) |
| The activity level (1-4) | The building colours, and a rooftop beacon from level 3 |
| The busiest day (earliest date among ties) | The landmark tower: 18 % taller, with a longer beacon |
| A day without contributions | A flat lot (`show_zero_tiles`), so quiet periods stay visible |
| Contributions per calendar month | The shape of the mountain ridges |
| The date range | The order along the city (`calendar` keeps chronological order) |

Buildings are scaled so the tallest one always stays on the canvas. A block that is too wide for the
canvas (for example several years in the `calendar` layout) gets smaller cells instead of being
cropped.

### Compatibility

| Setting | With `pixel-art` |
|---|---|
| `layout` | `calendar`, `compact`, `dense-grid`, `downtown`. `floating-island` and `wireframe` are rejected |
| `theme` | All 14. Every colour of the scene is mixed from the theme. A light theme with a warm accent (`profile-light`) gets an early-morning scene (dawn sky, low sun); `navy-cyan-light` keeps a pale sun |
| `height_preset`, `height_mode`, `building_scale`, `min_building_height`, `max_building_height` | Honoured |
| `show_windows`, `show_zero_tiles`, `show_tooltips`, `custom_title`, `id_prefix` | Honoured |
| `background` | `solid` paints the sky. `transparent` and `transparent-sky` leave the sky out (the scenery stays); `auto` is `solid` |
| `years`, `from`, `to`, input files | Honoured (they filter the data before drawing) |
| `width`, `height` | The scene is a 400 x 227 pixel grid shown "cover" style: `1200 x 680` (default) is exactly 3x, `800 x 454` is 2x; other sizes scale it without stretching and crop the edges |
| `view_angle` (`low`, `high`, `top-down`), `view_elevation` | **Rejected.** `view_angle: isometric` (the default) is always accepted |
| `tile_width`, `tile_height` (changed from 18 / 9) | **Rejected** |
| `building_style: solid` | **Rejected** (use `show_windows: false`) |
| `appearance: auto` | **Rejected** (the light/dark pair is an isometric feature; `resvg` and most previewers ignore `prefers-color-scheme` in images) |
| `pixel_art: false` (`--smooth`) | **Rejected**: the style always has crisp edges |
| `show_stars`, `show_platform`, `show_header`, `auto_fit` | Not used: the scene has no stars or platform, draws no header text, and always fits |
| `show_scenery: false` | Draws only the city on a plain sky and ground |

Examples of the messages:

```
illustration_style 'pixel-art' does not support layout 'wireframe'. Supported layouts: calendar, compact, dense-grid, downtown.
view_angle 'low' is only supported with illustration_style 'isometric' (got 'pixel-art').
illustration_style 'minimal-line-art' is planned but not available in this release. Available: isometric, pixel-art
```

### File size, rendering and determinism

- A full-year SVG is about 450 KB (about 30 KB compressed, which is what GitHub serves). The scene is
  drawn into a raster and written as one `<path>` per colour; the ordered dithering is what makes
  it larger than an isometric SVG. `--no-tooltips` saves about 30 KB.
- The checked-in pixel-art previews are each under 500,000 bytes and average under 450,000 bytes.
  The existing size budget for non-pixel-art previews is unchanged.
- It contains no scripts, images, `<use>` or external references and passes `check-svg`.
- Output is deterministic: integer pseudo-random numbers seeded from the date (never Python's salted
  `hash()`), no trigonometry, and sorted output, so the same input gives the same bytes on every
  platform and in every process.
- The root has `role="img"`, a `<title>` and a `<desc>` with the totals, like the isometric style.
  Tooltips are transparent rectangles over the buildings (visible when the SVG is inlined).

## Adding a style

A style is one registry entry plus one module: add a `StyleSpec` in
`src/contribution_city/renderer/styles/base.py` (name, description, the module with a
`render(renderer, dataset)` function, the layouts it supports and whether it rejects the
isometric-only options) and implement the module. `CityRenderer.render()` dispatches to it; the
CLI help, the validation messages and the tests that iterate `STYLE_SPECS` pick it up. Styles that
are designed but not built yet are listed in `PLANNED_STYLES` (`architectural-sketch`,
`minimal-line-art`, `reflective-skyline`, `detailed-architecture`); choosing one gives a clear
"planned but not available" error.

See also [`specs/illustration-styles.md`](specs/illustration-styles.md) for the design.
