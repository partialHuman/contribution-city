# Specification: illustration styles (target release 1.4.0)

| | |
|---|---|
| Status | **`pixel-art` implemented** (see "Implementation notes"); the other four styles are designed but not built. |
| Baseline | `main` @ `dfa6a41`, version 1.3.0 (tag `v1.3.0` = `96b08e0`) |
| Scope | A new `illustration_style` setting and five new renderers, plus the gallery and docs around them |
| Hard constraint | Default output stays **byte-identical** to 1.3.0 |

## Implementation notes (what the code does today)

Reviewed decisions and differences from the draft below:

- **Built:** the style registry and validation (`renderer/styles/`), the `isometric` dispatch
  (unchanged output), and `pixel-art` for the layouts `calendar`, `compact`, `dense-grid`, `downtown`.
  `architectural-sketch`, `minimal-line-art`, `reflective-skyline` and `detailed-architecture` are in
  `PLANNED_STYLES` and produce a "planned but not available" error.
- **Look:** the approved spike (calendar strip, bridge lowered along the drawn line and ending in a
  mountain, bushes on the empty land, early-morning scene for `profile-light`).
- **`view_angle: isometric` is accepted** with every style, because the GitHub Action always passes
  it; only `low`, `high`, `top-down` and `view_elevation` are rejected.
- **`show_header` and `auto_fit`** are not used by `pixel-art` (no header text; the scene always
  fits). `show_stars` and `show_platform` do not exist in this style. This is documented, not
  silent: see `docs/illustration-styles.md`.
- **`show_scenery`** (`city.show_scenery`, `--no-scenery`, action input `scenery`) turns the
  landscape off.
- **Determinism:** no trigonometry anywhere in the style; output is sorted so it does not depend on
  hash randomisation (a test runs separate processes with different `PYTHONHASHSEED`).
- **Size:** about 450 KB per full-year scene (decision 1 of the appendix: accepted for now). The
  preview size test has a separate 500 KB limit for the `illustration-styles` category.
- **Not built yet:** the other four styles, the wide block (`wide-grid`), `gallery --personal`,
  PNG gallery output for the new styles, baselines for the new visual cases (they are gallery-only
  until someone runs `contribution-city visual approve --yes --case ID` after review).


## 1. Goal

Turn Contribution City from an isometric skyline generator into a small city-illustration
engine: the same contribution dataset can be drawn as the existing isometric city, a pixel-art
scene, a loose architectural sketch, a minimal line drawing, a reflective skyline or a detailed
architectural drawing. In every style the contribution data must visibly determine the city
(which building is tall, how many buildings exist, what order they are in); it is never only
decoration.

Non-goals for 1.4.0: PNG output in `generate` or in the GitHub Action; an oblique projection for
the isometric renderer; camera angles for the new styles; the extra styles in section 12;
committing any personal contribution data.

## 2. Decisions already taken

1. Reference images map to styles by content (not by upload number):

   | Style | Reference | What it contributes |
   |---|---|---|
   | `pixel-art` | image 5 (Golden Gate scene) | dithered sky, ridge layers, water, bridge, outlined blocky buildings, bushes, road |
   | `reflective-skyline` | image 2 | thin outlines, tall narrow towers, mirrored fading reflection, waterline |
   | `minimal-line-art` | image 1 | clean uniform outlines, windows, bushes at ground level |
   | `architectural-sketch` | image 4 | loose hand-drawn strokes, light hatching, mixed tall and low buildings |
   | `detailed-architecture` | image 3 | dense towers, facade patterns, window grids, hatched sides |

2. `gallery/partialHuman/` is a **local** personalised gallery. It is produced by a new, reusable
   `contribution-city gallery --personal` workflow. Curated release previews live in
   `previews/illustration-styles/`. Personal contribution data and the full local gallery are not
   committed without separate approval (`/gallery/` is already in `.gitignore`).
3. PNG output exists only in gallery tooling, through the optional `visual` extra.
4. `architectural-sketch` with `downtown` is allowed and emits a warning that chronological order
   is not guaranteed.
5. No branch, commit, push, merge, tag, publish or release without explicit approval.

## 3. Concepts (to be added to the README and the examples guide)

| Concept | Question it answers | Setting(s) | Changes |
|---|---|---|---|
| Theme | Which colours? | `theme`, `appearance` | palette only |
| Layout | Where does each day go? | `layout` | placement of days on the grid |
| Height configuration | How tall is a day? | `height_preset`, `height_mode`, scale/min/max | count to height mapping |
| Viewing angle | From where is the isometric city seen? | `view_angle`, `view_elevation` | camera of the isometric renderer |
| **Illustration style** | **How is a building, street or scene drawn?** | `illustration_style` | geometry, strokes, scenery, projection family |

Styles consume the other four; they never redefine them. A style may restrict them (section 6),
and a restriction is always an explicit error or warning, never a silent ignore.

## 4. Architecture

### 4.1 Layers

```
dataset -> layout placement (existing) -> CityScene (new, style-agnostic)
        -> StyleSpec registry -> style renderer -> SVG string
                                  isometric adapter -> existing CityRenderer (unchanged)
```

- `renderer/styles/` (new package): `base.py` (`StyleSpec`, registry, validation), `scene.py`,
  `palette.py` (`StylePalette`), `strokes.py` (seeded deterministic strokes), `facade.py`
  (window grids, bands, piers, hatching), `isometric.py` (adapter), `pixel_art.py`,
  `line_art.py`, `sketch.py`, `detailed.py`, `reflective.py`.
- `RenderConfig.illustration_style: str = "isometric"`. `CityRenderer.render()` dispatches at its
  top; for `isometric` the existing code path runs untouched.
- `CityScene` is computed once per render: for every placed day it holds column, row, date, count,
  level and the height in pixels. Heights come from the existing height maths (preset, mode,
  scale, min, max) by composition (an internal `CityRenderer` instance supplies
  `_calculate_building_height`). Extracting that function into `presets.py` is a later refactor,
  not part of 1.4.0, because it would touch the byte-identical path.
- `StylePalette` derives `ink`, `paper`, `accent`, a four-step level ramp and window colours from
  the selected `Theme` with the existing `_mix`/`_shade`/`_luminance` helpers. Style modules
  contain no hex literals.
- `strokes.py` provides the only source of "hand-drawn" variation: an integer LCG seeded from a
  stable hash of the date (never Python's salted `hash()`), integer offsets, coordinates rounded
  to one decimal, and no trigonometry in jitter. This keeps output identical on Linux, Windows
  and macOS (all in the CI matrix).

### 4.2 Projections by style

| Style | Projection |
|---|---|
| `isometric` | existing (`IsoProjection`, camera presets) |
| `pixel-art` | integer-lattice 2:1 dimetric, drawn into an indexed raster, emitted as merged rectangles |
| `minimal-line-art`, `architectural-sketch`, `detailed-architecture`, `reflective-skyline` | frontal skyline with a light oblique side face; layout column gives x (a week in `calendar`), layout row gives a depth rank drawn back to front with thinner, lighter strokes towards the back |

### 4.3 SVG rules every style obeys

Well-formed XML; `role="img"`, `<title>` and `<desc>` with totals; ids unique and namespaced by
`id_prefix` (legacy ids when unset); no `<script>`, `<use>`, `<image>`, external references or
`data:` URIs (the existing `check_svg` stays strict); tooltips (`<title>` per building) honour
`show_tooltips`. Reflection therefore repeats the geometry string inside a mirrored `<g>` instead
of using `<use>`.

## 5. Configuration surface

| Interface | Name | Default |
|---|---|---|
| Python | `RenderConfig.illustration_style` | `"isometric"` |
| YAML | top-level `illustration_style` (beside `theme`, `layout`) | `isometric` |
| CLI | `--illustration-style {isometric,pixel-art,architectural-sketch,minimal-line-art,reflective-skyline,detailed-architecture}` | `isometric` |
| Action | input `illustration-style` (the 28th input) | `isometric` |
| YAML `city:` | `show_scenery` (bool): trees, ground detail and background scenery | `true` |

Choices in `--help` are generated from the registry. Precedence is unchanged (defaults, then YAML,
then CLI). `examples/config/all-options.yaml` lists both new keys, and the defaults-agree tests
cover all four interfaces. The action validates the enum early, like its other inputs.

## 6. Compatibility matrix and validation

Layouts:

| layout | pixel-art | architectural-sketch | minimal-line-art | reflective-skyline | detailed-architecture |
|---|---|---|---|---|---|
| calendar, compact, dense-grid | yes | yes | yes | yes | yes |
| downtown | yes | **yes, with warning** | yes | yes | yes |
| floating-island | error | error | error | error | error |
| wireframe | error | error | error | error | error |

Options (an "error" means a non-default value is rejected for that style):

| option | rule for the new styles |
|---|---|
| `view_angle`, `view_elevation` | error (camera presets belong to `isometric`) |
| `tile_width`, `tile_height` | error when not default |
| `building_style: solid` | error (`show_windows` is honoured) |
| `appearance: auto` | error in 1.4.0 (`resvg` also ignores `@media`, so it could not be tested) |
| `background: transparent-sky` | error for the four line/ink styles (no stars); allowed for `pixel-art` |
| `pixel_art: false` | error for `pixel-art`; for the others shape-rendering is chosen by the style |
| height preset, mode, scale, min, max | honoured by every style |
| `theme`, `id_prefix`, `show_tooltips`, `show_header`, `custom_title`, `width`, `height` | honoured |

Messages name the style, the offending option and the supported values, for example:

```
illustration_style 'pixel-art' does not support layout 'wireframe'.
Supported layouts: calendar, compact, dense-grid, downtown.
```
```
view_angle is only supported with illustration_style 'isometric' (got 'minimal-line-art').
```
```
warning: illustration_style 'architectural-sketch' with layout 'downtown' orders days by
activity, not by date; chronological order is not guaranteed.
```

`RenderConfig` raises `ValueError`; `AppConfig` wraps it as `ConfigError`; the CLI exits with
status 1 for errors and 2 for usage errors, as today. Warnings use `warnings.warn`, like the
existing background/transparent contradiction.

## 7. Style specifications

Common contribution mapping: one building per day with a count above zero; height from the
configured preset and mode; footprint or architectural archetype from the level (1 to 4); a zero
day is never dropped (see each style); `calendar`-family layouts keep chronological order along
x. Facade variation uses the date-seeded LCG, so equal input gives equal bytes.

**Budgets:** to be decided from the measurements in Appendix A (target was about 200 KB and about
a second per full-year render; the spike measured 188 KB for line art and 399 KB for pixel art,
both rendered in well under a second).

### 7.1 `isometric`
Adapter over the existing renderer. No behaviour change.

### 7.2 `pixel-art`
- Logical pixel grid (the spikes used 3 px per logical pixel: 400 x 227 for 1200 x 680), shown with
  `crispEdges` inside a `<g transform="scale(n)">` so `viewBox` still equals `width`/`height`; the
  palette is derived from the theme (39 to 50 colours measured; the limit is an open decision, see
  Appendix A).
- **City block is a rectangle.** Buildings sit on a skewed oblique lattice (week step `U` up and to
  the right, row step `V` down and to the right) so the block recedes towards the horizon like the
  reference. `calendar` is a 53 x 7 strip; a date-ordered wide block (26 x 14) was prototyped and
  would need a new layout (`wide-grid`), which is an open decision.
- Buildings are outlined blocks; three shade steps; lit and dark window pixels chosen from the
  count; the busiest day becomes a landmark tower; zero days are flat lot tiles.
- Scenery (when `show_scenery`): dithered sky and sun, two mountain ridges whose profiles come from
  monthly contribution totals, water, a suspension bridge, a headland that hides the bridge's far
  end, bush masses on the free land (right of the block, in front of it, beside the road), a road.
- **Bridge:** portal towers (two legs, cross beams, X braces, cap, finial, foam only where the tower
  stands in water), main and side-span cables that drop to just above the deck at midspan,
  suspenders every 3 px, a lit deck stripe. The deck follows a fixed line (left edge, logical
  y=155, to x=342, y=93) and ends behind the headland. These are canvas-specific constants in the
  spike; the implementation must derive them from the canvas size and the block position.
- **Bushes:** one outline around overlapping lobes, inner clump arcs, dithered shade; placed only on
  pixels that are still plain land, so they never cover buildings; larger towards the viewer.
- Emission: runs per colour merged into rectangles, one `<path>` per colour.

### 7.3 `minimal-line-art`
- Uniform stroke width, paper-filled faces so nearer buildings hide farther ones, a few windows or
  bands per face, a simple crown by level, bushes along the front baseline.
- Zero days: a bush or a low lot outline, so quiet periods are visible.

### 7.4 `architectural-sketch`
- Same skeleton as line art with seeded stroke wobble, doubled or overshooting corners, light
  hatching on one side face, fewer windows; stroke widths vary slightly.

### 7.5 `detailed-architecture`
- Densest facades: window grids, vertical piers, horizontal bands, hatched side faces, setbacks and
  spires chosen by level; stroke weight falls with depth.

### 7.6 `reflective-skyline`
- Tall narrow towers with thin outlines, a waterline, and a mirrored copy of the same geometry
  below it, faded with a gradient mask and broken by thin ripple lines.
- The mirrored group is built from the same strings as the original, so it cannot drift; a test
  checks the mirrored coordinates.

### 7.7 Themes
Measured on the 14 current themes: 12 have a background luminance of 0.08 or less (dark); only
`profile-light` (0.97) and `navy-cyan-light` (0.98) are light. Rule: ink and paper follow the
theme (light ink on a dark paper for dark themes, dark ink on a light paper for light themes).
Add a data-only theme `paper` (white paper, black ink) in `palettes.py`, so the references can be
matched; `blueprint` follows with the extra styles. A contrast test runs for every theme and style.

Pixel art on light themes: a light theme (background luminance above 0.5) whose level-4 accent is
warm (hue 20 to 65 degrees; today `profile-light`) gets an "early morning" treatment: a dawn sky from
soft blue to peach-gold, a low warm sun partly behind the ridge, hazy mountains, a pinkish water
reflection and blue-grey land, all mixed from the theme's own blue and gold. A light theme without
a warm accent (today `navy-cyan-light`) keeps a pale warm sun on its normal palette, because a
sunrise would need a warm colour the theme does not have.

Recommended (pending decision): add an optional theme data key, for example `warm_accent`, used only
by styles that need a warm highlight (sun, dawn sky, bridge). Setting it on `navy-cyan-light` to the
gold already used by the `profile` themes gives it a real dawn in the spike. Level colours stay
unchanged, so the isometric output stays byte-identical.

## 8. Gallery and previews

- `contribution-city gallery --personal [--input FILE] [--output DIR]`: defaults to
  `gallery/partialHuman/contributions.json` as input and `gallery/partialHuman/` as output; never
  fetches data; reuses the visual-tooling renderer, so it needs the `visual` extra for PNG and
  fails with the existing install hint otherwise; manifest without timestamps.
- Tree (as requested): `themes/`, `layouts/`, `combined/`, `illustration-styles/<style>/`,
  `height-modes/`, `height-presets/`, `viewing-angles/`, `contributions.json`, `manifest.json`,
  `README.md`. The `height-*`, `viewing-angles` and `combined` folders are isometric (documented
  in the gallery README).
- Each `illustration-styles/<style>/` folder contains the default render and each supported
  layout, as SVG plus a 2x PNG, with descriptive names, all at one canvas size; a
  `comparison` sheet (PNG and a small README) lines up all six styles on the same dataset.
- `previews/illustration-styles/` is generated from the synthetic `preview` fixture by
  `contribution-city previews` (and covered by `previews --check`); never hand-edited.

## 9. Testing plan

Per style: SVG validity and unique ids; determinism (two runs, same bytes); `id_prefix` isolation;
data preservation through the scene (one building per non-zero day, heights monotonic in count,
rendered top edge equals scene height); empty, single-day and sparse datasets; maximum heights;
all 14 themes plus contrast; every supported and rejected layout and option combination with exact
messages; height presets and modes; PNG export through the gallery tooling.
Compatibility: the 23 reference renders and `tiny_default.svg` snapshot unchanged; the 43 existing
baselines match; defaults agree across Python, CLI, YAML and action; `--help` lists every style.
Visual regression: new cases generated from the style registry; a curated set of about ten
baselines, written only by `contribution-city visual approve --yes --case ID` after review.

## 10. Acceptance criteria

1. Default output is byte-identical to 1.3.0 and the existing suite passes unmodified.
2. Every style produces valid, deterministic, id-unique SVG for all supported layouts and all 14
   themes (plus `paper`).
3. Contribution data is preserved as in section 9 for every style.
4. Unsupported combinations fail with the messages above; the downtown warning is emitted.
5. Reflection geometry equals the mirrored original.
6. `contribution-city gallery --personal` reproduces the gallery tree from a saved dataset without
   network access.
7. Docs: README concepts section, illustration-style reference, CLI and config reference,
   examples guide, gallery README and changelog are updated in the same release.
8. CI is green on the full matrix and the Linux `visual` job.

## 11. Roadmap and atomic commits

Each commit must pass `ruff check`, `ruff format --check`, `pytest -m "not baseline"`,
`contribution-city previews --check --readme README.md`; commits touching rendering also run
`contribution-city visual check`.

0. Release hygiene (separate): README version note and PyPI install line; floating `v1` tag.
1. `feat:` style registry, `illustration_style` on all four interfaces, validation, isometric
   adapter. Gate: zero output change.
2. `feat:` `CityScene`, `StylePalette`, `strokes.py`, `paper` theme. Gate: unit tests only.
3. `feat:` `minimal-line-art`.
4. `feat:` `architectural-sketch`.
5. `feat:` `detailed-architecture`.
6. `feat:` `reflective-skyline`.
7. `feat:` `pixel-art`.
8. `test:` visual cases; baselines proposed, approved by the maintainer.
9. `feat:` `gallery --personal` and `previews/illustration-styles/`.
10. `docs:` documentation and changelog.
11. Release preparation (version bump, changelog date, `publish-pypi.yml` pins), only on request.

## 12. Additional styles (feasibility only)

| Style | Feasibility | Notes | Priority |
|---|---|---|---|
| Blueprint City | high | `blueprint` theme plus construction lines on `detailed-architecture` | P1 |
| Neon Outline | high | `minimal-line-art` on a dark theme with a double-stroke glow | P1 |
| Monochrome Ink | medium | needs the cross-hatch primitive from the sketch style | P2 |
| Retro Comic | medium-low | halftone `<pattern>`; large visual QA effort | P3 |
| Isometric Watercolor | low | needs filters or textures; resvg support, size and determinism are risks | defer |

## 13. Risks

- Touching the default path: avoided by dispatching first and leaving `CityRenderer` untouched.
- Naming overlap between the `pixel_art` flag (shape-rendering) and the `pixel-art` style:
  documented, contradictory values rejected.
- Floating-point differences across platforms: integer jitter, rounded output.
- File size and render time of dense facades: measured in the spike and enforced by tests.
- Hidden days: in frontal styles, nearer buildings can hide farther ones. Depth offsets and the
  per-building tooltips mitigate this; see the spike appendix.
- Baselines are Linux and resvg 0.5.0 only, like the existing ones.

## 14. Open questions

1. Size budget for `pixel-art` (Appendix A, finding 2).
2. Whether depth scaling applies to building heights in the frontal styles (finding 3).
3. How visible a zero day must be in the frontal styles (finding 6).
4. Pixel size and the canvas rounding rule for `pixel-art` (finding 5).
5. Colour limit for `pixel-art` (finding 4; measured range is now 39 to 50, Appendix A finding 13).
6. `calendar` strip or a new `wide-grid` layout for pixel art (Appendix A finding 10).
7. Canvas: keep 16:9 (1200 x 680) for pixel art, or 4:3 like the reference.
8. Whether `navy-cyan-light` should gain a warm accent so it can have a dawn too.

## Appendix A: spike findings

Throwaway spike, outside the repository (`spike/spike.py`, not for merging). It reuses the
repository's dataset model, `LAYOUT_SPECS`, height maths and themes. **Dataset: the repository's
`full-year` test fixture (365 days, 108 zero days, busiest day 38), not your contributions.**
Not covered by the spike: sketch jitter, reflection, detailed facades, `id_prefix`, tests, the
other layouts, your real dataset.

| Output | Layout, theme | Size (raw / gzip) | Time | `check_svg` | Deterministic |
|---|---|---|---|---|---|
| `minimal-line-art_paper` | calendar, ink on white | 188 KB / 42 KB | 0.02 s | ok | yes |
| `minimal-line-art_navy-cyan` | calendar, dark theme | 188 KB / 42 KB | 0.02 s | ok | yes |
| `pixel-art_navy-cyan` | dense-grid | 399 KB / 25 KB | 0.13 s | ok | yes |
| `pixel-art_sunset-neon` | dense-grid | 399 KB / 25 KB | 0.12 s | ok | yes |

In every output the number of buildings equals the number of days with contributions (257 of 257),
and heights are monotonic in count (see finding 3 for the condition).

Findings:

1. **Both directions look viable.** Line art reads like reference image 1; pixel art reproduces the
   structure of reference image 5 (dithered sky and halo, ridges, water, bridge, outlined blocks,
   bushes, road). Dark themes work for line art by the ink/paper rule without extra palette data;
   the white-paper look needs the planned data-only `paper` theme.
2. **Pixel-art size.** 33,025 rectangles, 399 KB raw but 25 KB gzipped. Ordered dithering causes
   about 70 % of the rectangles: with hard colour bands the same scene is 122 KB raw (20 KB gzip).
   Options: accept it, dither only the halo and horizon, or use a larger pixel size (not
   measured). Needs a decision.
3. **Depth scaling and the data check.** Frontal ranks are drawn smaller towards the back, so
   absolute rendered height is not monotonic in count across ranks (the first run reported
   `False`). Tests must compare the depth-normalised height, or depth scaling must not apply to
   height. Needs a decision.
4. **Palette.** Pixel art derived 39 to 44 colours from the theme (three faces for four levels,
   windows, scenery). The specification's earlier "about 24" does not hold unless levels or
   scenery colours are merged.
5. **Canvas and `check_svg`.** A logical-pixel `viewBox` (400 x 226.7) fails the existing check that
   `viewBox` equals `width`/`height`; a `scale()` group passes without changing `svgcheck.py`.
   680 / 3 is not an integer, so the last pixel row is cropped by a third; the real rule must
   round the canvas or letterbox it.
6. **Zero days.** In line art only front-rank zero days are visible (as bushes); zero days in other
   ranks are low lots that are barely visible. Pixel-art lots are visible. The frontal styles need
   a stronger lot mark if quiet periods must remain visible.
7. **Hidden days.** Nearer buildings hide parts of farther ones in the frontal styles; tooltips
   and the depth offsets help, but a hidden-day measure should be part of the acceptance tests.
8. **Canvas fit.** A fixed height factor left 40 % of the canvas empty; the fit must be computed
   from the tallest rendered building (with headroom for spires). The spike now does this.
9. **Layouts not yet seen.** Pixel art was only rendered with `dense-grid` (a diamond block like
   the reference); `calendar` would give a long diagonal band that needs its own composition.

### Spike 2: rectangular block, new bridge, bushes, all 14 themes

Same conditions as above (outside the repository, `spike/spike2.py` on top of `spike/spike.py`, the
`full-year` fixture, not your data). Changes after review of the first renders:

10. **Rectangular block.** The first spike drew `dense-grid` as a square diamond. The reference
    shows a rectangle, so the second spike places cells on a skewed oblique lattice
    (`U` = (6, -1.5), `V` = (6, 2.5) screen pixels). `calendar` gives a true rectangle but a thin
    53 x 7 strip. A date-ordered 26 x 14 block looks closest to the reference but is not an existing
    layout (it would be a new `wide-grid` layout). Both pass all checks.
11. **Bridge.** Rebuilt as a suspension bridge (portal towers, cables, suspenders, lit deck). Its
    deck follows a line you drew on a render and ends behind a mountain headland. A headland has to
    start below the deck and climb above it, otherwise it would hide the deck in the middle span as
    well. All bridge positions are constants in the spike.
12. **Bushes.** A bush mass with one outline, inner arcs and dithered shade, placed only on free
    land. They are the main size cost: 87 masses in the front area made the SVG 454 KB; thinning to
    43 masses gave 450 KB (the first pass at the right side alone was about 25 KB).
13. **Themes.** All 14 themes render valid, deterministic SVG with 39 to 50 colours each (about
    450 KB raw, 30 KB gzip). Light themes needed their own sun colour; `profile-light` also gets the
    dawn treatment (section 7.7).
14. **Current measurements (calendar strip).** 450 to 454 KB raw / 30 KB gzip, 37,000 rectangles;
    wide block 434 to 441 KB raw / 28 to 29 KB gzip. The size budget question (finding 2) is
    therefore larger than first measured: bushes add roughly 50 KB.

### Validation on a real, sparse dataset (generic findings)

The spike was validated on a real one-year profile in which most days are empty. The dataset and the
full measurement report are local and are not part of this specification. Verified findings:

15. **Technical gates passed.** 16 of 16 renders (pixel art and line art, `calendar` and `wide`, four
    themes each) are valid, deterministic across repeated runs and across fresh processes, and render
    non-blank PNGs that are byte-identical on re-render. Renderer time was well under a second.
16. **Sparse data decides the look.** When most days are empty, the empty-day mark is most of the
    picture. In the spike, lot tiles were too faint in the pixel-art calendar strip and produced a
    dither texture in the wide block; in line art they became flat stacked slabs. A clear lot mark
    (outline, street grid or distinct colour) is a requirement, not a polish item.
17. **Height saturation.** The default `standard / power` height mode gives the busiest days the same
    height (several days share the cap). Every other mode keeps distinct counts distinct. The 1.3.0
    default must not change; tests must check that the busiest day is visibly distinct in each style,
    and the documentation should recommend `sqrt` or `linear` for sparse profiles.
18. **Frontal `wide` arrangement is not viable for line art.** The back-rank stagger pushes a building
    past the canvas edge and fans the lot slabs out. Line-art styles support the calendar family only,
    and any stagger must be clamped to the canvas.
19. **Verifiability from the output.** Line art carries per-day tooltips, so totals, dates and counts can
    be recovered from the SVG and checked. Pixel art cannot: its `<desc>` has the total and day count
    but no username or date range, and it has no per-day data. Every style should put the username and
    date range in `<desc>`; tests for pixel art use the scene model.
20. **Bridge alignment can be regression-tested** by reading rendered pixels back and matching the deck
    signature along the line (exact on every visible column in the spike, none beyond the end). The
    bridge constants must be derived from the canvas size and block position.
21. **Pixel-art size is almost independent of the data** (scenery and bushes dominate), unlike line art,
    which scales with the number of active days. The size budget (finding 2) must be set per style.
22. **Recommendations to decide:** `calendar` as the pixel-art default with `wide-grid` as an optional
    later layout; 16:9 (1200 x 680) as the default canvas with parametric scene geometry so other
    aspect ratios can follow (a true 4:3 was not rendered); `warm_accent` for `navy-cyan-light`.
