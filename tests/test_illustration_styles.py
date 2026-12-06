"""Illustration styles (new in 1.4): the registry, the validation rules and the pixel-art style."""

from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
import warnings
from html import unescape
from pathlib import Path

import pytest

from contribution_city.cli import create_parser, main
from contribution_city.config import AppConfig, ConfigError
from contribution_city.models import ContributionDataSet
from contribution_city.renderer import CityRenderer, RenderConfig
from contribution_city.renderer.layouts import LAYOUT_NAMES
from contribution_city.renderer.styles import (
    DEFAULT_STYLE,
    PLANNED_STYLES,
    STYLE_NAMES,
    STYLE_SPECS,
    validate_style,
)
from contribution_city.renderer.styles.pixel_art import LH, LW, build_palette
from contribution_city.renderer.themes import THEMES, get_theme
from contribution_city.svgcheck import check_svg
from contribution_city.visual.cases import build_cases, raw_cases
from contribution_city.visual.fixtures import FIXTURES, build_fixture
from contribution_city.visual.render import svg_to_image

ROOT = Path(__file__).parent.parent
FULL = build_fixture("full-year")
PIXEL_LAYOUTS = STYLE_SPECS["pixel-art"].layouts


def px(dataset=FULL, **options) -> str:
    options.setdefault("illustration_style", "pixel-art")
    return CityRenderer(RenderConfig(**options)).render(dataset)


def tooltips(svg: str) -> list[tuple[str, int, float]]:
    """(date, count, rectangle height) of every building tooltip."""
    found = re.findall(
        r'<rect [^>]*height="([\d.]+)"[^>]*data-count="(\d+)"><title>([^<]*)</title>', svg
    )
    return [(unescape(t).split(":")[0], int(c), float(h)) for h, c, t in found]


class TestRegistry:
    def test_names_and_default(self) -> None:
        assert STYLE_NAMES == ("isometric", "pixel-art")
        assert DEFAULT_STYLE == "isometric" == RenderConfig().illustration_style
        assert AppConfig().illustration_style == "isometric"
        assert not set(PLANNED_STYLES) & set(STYLE_NAMES)

    def test_every_style_has_a_description_and_known_layouts(self) -> None:
        for name, spec in STYLE_SPECS.items():
            assert spec.name == name and spec.description
            assert set(spec.layouts) <= set(LAYOUT_NAMES)

    def test_defaults_agree_across_python_yaml_cli_and_action(self) -> None:
        import yaml

        action = yaml.safe_load((ROOT / "action.yml").read_text(encoding="utf-8"))
        assert action["inputs"]["illustration-style"]["default"] == "isometric"
        assert action["inputs"]["scenery"]["default"] == "true"
        cfg = AppConfig.from_dict({})
        assert cfg.illustration_style == "isometric" and cfg.city.show_scenery is True
        assert cfg.to_render_config().illustration_style == "isometric"
        args = create_parser().parse_args(["generate"])
        assert args.illustration_style is None and args.show_scenery is None  # = keep the default

    def test_cli_help_lists_every_style(self, capsys: pytest.CaptureFixture[str]) -> None:
        with pytest.raises(SystemExit):
            main(["--help"])
        out = capsys.readouterr().out
        for name in STYLE_NAMES:
            assert name in out
        assert "--illustration-style" in out and "--no-scenery" in out


class TestBackwardCompatibility:
    def test_explicit_isometric_is_byte_identical_to_the_default(self) -> None:
        default = CityRenderer(RenderConfig(show_header=False)).render(FULL)
        explicit = CityRenderer(
            RenderConfig(show_header=False, illustration_style="isometric")
        ).render(FULL)
        assert explicit == default

    def test_show_scenery_does_not_change_the_isometric_output(self) -> None:
        a = CityRenderer(RenderConfig()).render(FULL)
        b = CityRenderer(RenderConfig(show_scenery=False)).render(FULL)
        assert a == b

    @pytest.mark.parametrize("layout", LAYOUT_NAMES)
    def test_every_isometric_layout_is_still_accepted(self, layout: str) -> None:
        assert check_svg(CityRenderer(RenderConfig(layout=layout)).render(FULL)).ok

    def test_visual_case_keys_of_isometric_cases_ignore_the_new_fields(self) -> None:
        case = next(c for c in raw_cases() if c.id == "theme-navy-cyan")
        settings = case.effective_settings()
        assert "illustration_style" not in settings and "show_scenery" not in settings

    def test_pixel_art_cases_are_gallery_only_until_a_human_approves_them(self) -> None:
        cases = [c for c in build_cases() if "pixel-art" in c.tags]
        assert len(cases) >= 14
        assert not any(c.baseline for c in cases)  # baselines are written only by `visual approve`
        themes = {c.options.get("theme") for c in cases}
        assert set(THEMES) <= themes | {"navy-cyan"}


class TestValidation:
    def test_unknown_and_planned_styles(self) -> None:
        with pytest.raises(
            ValueError, match="Unknown illustration_style 'neon'.*isometric, pixel-art"
        ):
            CityRenderer(RenderConfig(illustration_style="neon"))
        for name in PLANNED_STYLES:
            with pytest.raises(ValueError, match=f"'{name}' is planned but not available"):
                CityRenderer(RenderConfig(illustration_style=name))

    @pytest.mark.parametrize("layout", ["floating-island", "wireframe"])
    def test_unsupported_layouts_are_rejected_with_the_supported_list(self, layout: str) -> None:
        with pytest.raises(ValueError) as err:
            CityRenderer(RenderConfig(illustration_style="pixel-art", layout=layout))
        msg = str(err.value)
        assert "'pixel-art'" in msg and f"'{layout}'" in msg
        assert "Supported layouts: calendar, compact, dense-grid, downtown." in msg

    @pytest.mark.parametrize(
        ("options", "needle"),
        [
            ({"view_angle": "low"}, "view_angle 'low' is only supported"),
            ({"view_angle": "top-down"}, "view_angle 'top-down' is only supported"),
            ({"view_elevation": 40.0}, "view_elevation is only supported"),
            ({"tile_width": 20.0}, "tile_width and tile_height are only supported"),
            ({"tile_height": 12.0}, "tile_width and tile_height are only supported"),
            ({"building_style": "solid"}, "building_style 'solid' is only supported"),
            ({"appearance": "auto", "theme": "profile"}, "appearance 'auto' is only supported"),
            ({"pixel_art": False}, "pixel_art=False"),
        ],
    )
    def test_isometric_only_settings_are_rejected(self, options: dict, needle: str) -> None:
        with pytest.raises(ValueError, match=re.escape(needle)):
            CityRenderer(RenderConfig(illustration_style="pixel-art", **options))

    def test_the_neutral_isometric_view_angle_is_accepted(self) -> None:
        # the GitHub Action always passes --view-angle isometric
        assert check_svg(px(view_angle="isometric")).ok

    def test_isometric_still_accepts_all_of_those_settings(self) -> None:
        for options in (
            {"view_angle": "low"},
            {"view_elevation": 40.0},
            {"building_style": "solid"},
            {"layout": "wireframe"},
            {"layout": "floating-island"},
            {"pixel_art": False},
        ):
            assert check_svg(CityRenderer(RenderConfig(**options)).render(FULL)).ok

    def test_validate_style_returns_no_warnings_for_supported_combinations(self) -> None:
        assert validate_style(RenderConfig(illustration_style="pixel-art")) == []

    def test_no_warning_is_emitted_for_a_valid_pixel_art_config(self) -> None:
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            px()

    def test_config_errors_for_yaml_values(self) -> None:
        with pytest.raises(ConfigError, match="does not support layout 'wireframe'"):
            AppConfig.from_dict({"illustration_style": "pixel-art", "layout": "wireframe"})
        with pytest.raises(ConfigError, match="view_angle 'high' is only supported"):
            AppConfig.from_dict({"illustration_style": "pixel-art", "city": {"view_angle": "high"}})
        with pytest.raises(ConfigError, match="Unknown illustration_style"):
            AppConfig.from_dict({"illustration_style": "watercolor"})
        cfg = AppConfig.from_dict(
            {
                "illustration_style": "pixel-art",
                "layout": "dense-grid",
                "city": {"show_scenery": False},
            }
        )
        rc = cfg.to_render_config()
        assert rc.illustration_style == "pixel-art" and rc.show_scenery is False

    def test_cli_rejects_a_bad_combination_with_a_readable_message(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        out = tmp_path / "x.svg"
        code = main(
            [
                "generate",
                "--input",
                str(ROOT / "examples/sample-contributions.json"),
                "--illustration-style",
                "pixel-art",
                "--layout",
                "wireframe",
                "--output",
                str(out),
            ]
        )
        assert code == 1 and not out.exists()
        assert "does not support layout 'wireframe'" in capsys.readouterr().err

    def test_cli_rejects_an_unknown_style_value(self) -> None:
        with pytest.raises(SystemExit) as err:
            main(["generate", "--illustration-style", "sketch"])
        assert err.value.code == 2

    def test_cli_writes_a_pixel_art_svg(self, tmp_path: Path) -> None:
        out = tmp_path / "px.svg"
        code = main(
            [
                "generate",
                "--input",
                str(ROOT / "examples/sample-contributions.json"),
                "--illustration-style",
                "pixel-art",
                "--theme",
                "profile-light",
                "--output",
                str(out),
            ]
        )
        svg = out.read_text(encoding="utf-8")
        assert code == 0 and "Pixel-art city scene" in svg and check_svg(svg).ok

    def test_yaml_example_renders_pixel_art(self) -> None:
        cfg = AppConfig.from_file(ROOT / "examples/config/pixel-art.yaml")
        svg = CityRenderer(cfg.to_render_config()).render(
            ContributionDataSet.from_file(ROOT / "examples/sample-contributions.json")
        )
        assert "Pixel-art city scene" in svg


class TestPixelArtRendering:
    @pytest.mark.parametrize("theme", list(THEMES))
    def test_every_theme_gives_a_valid_scene(self, theme: str) -> None:
        svg = px(theme=theme)
        report = check_svg(svg)
        assert report.ok and not report.warnings, (theme, report)

    @pytest.mark.parametrize("layout", PIXEL_LAYOUTS)
    def test_every_supported_layout_gives_a_valid_scene(self, layout: str) -> None:
        svg = px(layout=layout)
        assert check_svg(svg).ok
        assert len(tooltips(svg)) == sum(1 for d in FULL.days if d.count > 0)

    @pytest.mark.parametrize("name", list(FIXTURES))
    def test_every_fixture_renders_including_empty_and_sparse_data(self, name: str) -> None:
        data = build_fixture(name)
        svg = px(data)
        assert check_svg(svg).ok
        assert len(tooltips(svg)) == sum(1 for d in data.days if d.count > 0)

    def test_empty_dataset_shows_a_message_and_no_buildings(self) -> None:
        svg = px(build_fixture("empty"))
        assert "No contribution data to display" in svg and not tooltips(svg)
        assert "Contribution city with no contribution data." in svg

    def test_the_output_is_deterministic(self) -> None:
        assert px() == px()
        assert px(theme="sunset-neon", layout="downtown") == px(
            theme="sunset-neon", layout="downtown"
        )

    def test_the_output_does_not_depend_on_hash_randomisation(self) -> None:
        code = (
            "import hashlib;from contribution_city.renderer import CityRenderer, RenderConfig;"
            "from contribution_city.visual.fixtures import build_fixture;"
            "s=CityRenderer(RenderConfig(illustration_style='pixel-art',theme='profile-light'))"
            ".render(build_fixture('full-year'));print(hashlib.sha256(s.encode()).hexdigest())"
        )
        local = hashlib.sha256(px(theme="profile-light").encode()).hexdigest()
        for seed in ("1", "4242"):
            run = subprocess.run(
                [sys.executable, "-c", code],
                capture_output=True,
                text=True,
                env={**os.environ, "PYTHONHASHSEED": seed},
                timeout=120,
            )
            assert run.stdout.strip() == local, run.stderr

    def test_no_trigonometry_in_the_style_so_platforms_agree(self) -> None:
        source = (ROOT / "src/contribution_city/renderer/styles/pixel_art.py").read_text("utf-8")
        for banned in ("math.sin", "math.cos", "math.tan", "math.hypot", "math.atan", "random."):
            assert banned not in source

    def test_the_svg_has_no_scripts_images_or_external_references(self) -> None:
        svg = px(build_fixture("special-chars"))
        assert not re.search(
            r"<(script|image|use|foreignObject)\b|href=|@import|http",
            svg.replace("http://www.w3.org/2000/svg", ""),
        )

    def test_hostile_text_is_escaped(self) -> None:
        data = build_fixture("special-chars")
        svg = px(data, custom_title="</title><script>alert(1)</script>")
        assert "<script>" not in svg and check_svg(svg).ok
        assert "&lt;script&gt;" in svg

    def test_accessible_name_and_description(self) -> None:
        svg = px(custom_title="My city")
        assert 'role="img"' in svg and '<title id="cc-title">My city</title>' in svg
        assert f"{FULL.total_contributions:,} contributions" in svg
        assert f"Busiest day: {FULL.max_count} contributions" in svg

    def test_canvas_and_scale(self) -> None:
        default = px()
        assert 'width="1200" height="680" ' in default and 'viewBox="0 0 1200 680"' in default
        assert 'transform="scale(3)"' in default  # 400 x 227 logical pixels, exactly 3x
        assert 'transform="scale(2)"' in px(width=800, height=454)
        odd = px(width=1000, height=500)
        assert check_svg(odd).ok and "scale(" in odd
        assert px(width=300, height=200) and check_svg(px(width=300, height=200)).ok

    def test_the_logical_grid_matches_the_documented_size(self) -> None:
        assert (LW, LH) == (400, 227)
        assert check_svg(px(width=LW * 3, height=LH * 3)).ok


class TestContributionDataDecidesTheCity:
    def test_one_building_per_day_with_contributions_carrying_its_count(self) -> None:
        tips = tooltips(px())
        assert sorted((d, c) for d, c, _ in tips) == sorted(
            (d.date, d.count) for d in FULL.days if d.count > 0
        )

    def test_building_height_grows_with_the_count(self) -> None:
        tips = tooltips(px())
        busiest = min((t for t in tips if t[1] == FULL.max_count), key=lambda t: t[0])
        others = sorted((c, h) for d, c, h in tips if (d, c) != busiest[:2])
        for (_, h1), (_, h2) in zip(others, others[1:], strict=False):
            assert h1 <= h2
        assert busiest[2] >= max(h for _, h in others)  # the landmark is the tallest

    def test_the_landmark_is_the_busiest_day(self) -> None:
        tips = tooltips(px(layout="dense-grid"))
        top = max(tips, key=lambda t: t[2])
        assert top[1] == FULL.max_count

    def test_height_presets_and_modes_change_the_scene(self) -> None:
        standard = max(h for *_, h in tooltips(px()))
        tall = max(h for *_, h in tooltips(px(height_preset="tall")))
        assert tall > standard
        assert px(height_mode="linear") != px(height_mode="power")
        assert px(height_mode="sqrt") != px(height_mode="log")
        assert px(building_scale=0.5) != px()

    def test_the_tallest_building_always_stays_on_the_canvas(self) -> None:
        for options in (
            {"height_preset": "tall"},
            {"building_scale": 5.0, "min_building_height": 40.0, "max_building_height": 400.0},
        ):
            svg = px(layout="compact", **options)
            ys = [float(y) for y in re.findall(r'<rect x="[\d.]+" y="(-?[\d.]+)"', svg)]
            assert ys and min(ys) >= 0, options

    def test_days_without_contributions_are_lots_that_can_be_hidden(self) -> None:
        with_lots = px()
        without = px(show_zero_tiles=False)
        assert with_lots != without and len(without) < len(with_lots)

    def test_windows_can_be_hidden(self) -> None:
        assert px(show_windows=False) != px()

    def test_a_different_month_profile_reshapes_the_mountains(self) -> None:
        a = px(build_fixture("two-years").restrict("2024-01-01", "2024-12-31", []))
        b = px(build_fixture("two-years").restrict("2025-01-01", "2025-12-31", []))
        assert a != b

    def test_a_block_wider_than_the_canvas_shrinks_instead_of_being_cropped(self) -> None:
        wide = px(build_fixture("two-years"))
        assert check_svg(wide).ok
        xs = [float(x) for x in re.findall(r'<rect x="(-?[\d.]+)" y=', wide)]
        w = [float(x) for x in re.findall(r'<rect x="[\d.-]+" y="[\d.-]+" width="([\d.]+)"', wide)]
        assert min(xs) >= 0 and max(x + ww for x, ww in zip(xs, w, strict=True)) <= LW


class TestOptionsAreHonoured:
    def test_tooltips(self) -> None:
        on, off = px(), px(show_tooltips=False)
        assert tooltips(on) and not tooltips(off) and "<title>" not in off.split("</desc>")[1]
        assert len(off) < len(on)
        assert re.search(r"<title>\d{4}-\d{2}-\d{2}: \d+ contributions?</title>", on)

    def test_one_contribution_is_singular(self) -> None:
        data = ContributionDataSet.from_dict([{"date": "2025-03-01", "count": 1}])
        assert "2025-03-01: 1 contribution</title>" in px(data)

    def test_id_prefix_namespaces_the_ids_and_lets_scenes_share_a_page(self) -> None:
        a, b = px(id_prefix="one"), px(theme="cyberpunk", id_prefix="two")
        ids_a, ids_b = set(re.findall(r' id="([^"]+)"', a)), set(re.findall(r' id="([^"]+)"', b))
        assert ids_a == {"one-title", "one-desc"} and ids_b == {"two-title", "two-desc"}
        assert not ids_a & ids_b and 'class="one"' in a
        assert px().count(' id="') == 2 and 'id="cc-title"' in px()  # legacy ids without a prefix

    def test_background_modes(self) -> None:
        solid = svg_to_image(px(show_scenery=False), 600)
        assert solid.getpixel((0, 0))[3] == 255
        for mode in ("transparent", "transparent-sky"):
            clear = svg_to_image(px(background=mode), 600)
            assert clear.getpixel((0, 0))[3] == 0
        auto = svg_to_image(px(background="auto"), 600)
        assert auto.getpixel((0, 0))[3] == 255
        assert len(px(background="transparent")) < len(px())

    def test_legacy_transparent_flag_still_works(self) -> None:
        assert svg_to_image(px(transparent=True), 600).getpixel((0, 0))[3] == 0

    def test_show_scenery_false_draws_only_the_city(self) -> None:
        city = px(show_scenery=False)
        assert check_svg(city).ok and len(city) < len(px())
        assert len(tooltips(city)) == len(tooltips(px()))

    def test_header_and_stars_options_do_not_break_the_style(self) -> None:
        svg = px(show_header=False, show_stars=False, show_platform=False, auto_fit=False)
        assert check_svg(svg).ok


class TestThemes:
    def test_all_colours_come_from_the_theme(self) -> None:
        a = px(theme="navy-cyan")
        b = px(theme="sunset-neon")
        colours_a = set(re.findall(r'fill="(#[0-9A-Fa-f]{6})"', a))
        colours_b = set(re.findall(r'fill="(#[0-9A-Fa-f]{6})"', b))
        assert colours_a and colours_b and len(colours_a & colours_b) < len(colours_a) // 2

    def test_a_scene_uses_a_limited_palette(self) -> None:
        for theme in THEMES:
            n = len(set(re.findall(r'<path fill="(#[0-9A-Fa-f]{6})"', px(theme=theme))))
            assert 30 <= n <= 60, (theme, n)

    def test_light_themes_get_a_visible_sun_and_only_the_warm_one_a_dawn(self) -> None:
        warm = build_palette(get_theme("profile-light"))
        cool = build_palette(get_theme("navy-cyan-light"))
        dark = build_palette(get_theme("navy-cyan"))
        assert warm["dawn"] and not cool["dawn"] and not dark["dawn"]
        from contribution_city.renderer.svg import _luminance

        assert _luminance(warm["sun"]) > 0.5 and _luminance(cool["sun"]) > 0.4
        assert _luminance(warm["sky"][0]) < 0.97  # the early-morning sky is not plain white

    def test_dark_themes_keep_a_dark_sky(self) -> None:
        from contribution_city.renderer.svg import _luminance

        for theme in THEMES:
            t = get_theme(theme)
            if _luminance(t.bg_top) < 0.5:
                assert _luminance(build_palette(t)["sky"][0]) < 0.5


class TestPreviewsAndExamples:
    def test_the_gallery_has_pixel_art_previews_that_reproduce_from_their_flags(self) -> None:
        from contribution_city.previews import full_cli, preview_specs

        specs = [s for s in preview_specs() if s.category == "illustration-styles"]
        # one preview per registered theme, in registry order
        assert [s.options["theme"] for s in specs] == list(THEMES)
        assert len(specs) == len(THEMES) == 14
        for spec in specs:
            args = full_cli(spec)
            assert "--illustration-style" in args and "pixel-art" in args
            assert args[args.index("--width") + 1] == "800"

    def test_the_example_workflow_uses_the_new_input(self) -> None:
        text = (ROOT / "examples/workflows/pixel-art-city.yml").read_text(encoding="utf-8")
        assert "illustration-style: pixel-art" in text
