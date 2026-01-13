"""Feature tests for textual-map - zoom, pan, styling."""

import asyncio
import json
import tempfile
from pathlib import Path

from textual.app import App, ComposeResult
from textual.pilot import Pilot

from textual_map.cli import MapApp
from textual_map.widget import MapWidget


async def wait_for_render(pilot: Pilot) -> None:
    """Wait for the map to render tiles."""
    await asyncio.sleep(2)
    await pilot.pause()


# --- Zoom-to-cursor tests ---


def test_zoom_in_at_center(snap_compare):
    """Test zoom in at screen center - center should stay roughly same."""
    app = MapApp(lat=50.0, lon=10.0, zoom=4)

    async def zoom_at_center(pilot: Pilot) -> None:
        await wait_for_render(pilot)
        widget = pilot.app.query_one(MapWidget)
        # Zoom at center (40, 12 for 80x24 terminal)
        widget._zoom_to_cursor(40, 12, 0.5)
        widget._zoom_to_cursor(40, 12, 0.5)
        await asyncio.sleep(1)
        await pilot.pause()

    assert snap_compare(
        app,
        terminal_size=(80, 24),
        run_before=zoom_at_center,
    )


def test_zoom_in_at_corner(snap_compare):
    """Test zoom in at corner - should pan toward that corner."""
    app = MapApp(lat=50.0, lon=10.0, zoom=4)

    async def zoom_at_corner(pilot: Pilot) -> None:
        await wait_for_render(pilot)
        widget = pilot.app.query_one(MapWidget)
        # Zoom at bottom-right corner
        widget._zoom_to_cursor(70, 20, 0.5)
        widget._zoom_to_cursor(70, 20, 0.5)
        await asyncio.sleep(1)
        await pilot.pause()

    assert snap_compare(
        app,
        terminal_size=(80, 24),
        run_before=zoom_at_corner,
    )


def test_zoom_out_at_corner(snap_compare):
    """Test zoom out at corner - should pan away from that corner."""
    app = MapApp(lat=50.0, lon=10.0, zoom=6)

    async def zoom_out_corner(pilot: Pilot) -> None:
        await wait_for_render(pilot)
        widget = pilot.app.query_one(MapWidget)
        # Zoom out at top-left corner
        widget._zoom_to_cursor(10, 5, -0.5)
        widget._zoom_to_cursor(10, 5, -0.5)
        await asyncio.sleep(1)
        await pilot.pause()

    assert snap_compare(
        app,
        terminal_size=(80, 24),
        run_before=zoom_out_corner,
    )


# --- Custom style tests ---


def test_custom_style_minimal(snap_compare):
    """Test with minimal custom style (water only)."""
    style_data = {
        "version": 1,
        "name": "minimal",
        "background": 16,
        "layers": [
            {
                "id": "water",
                "source-layer": "water",
                "type": "fill",
                "color": 69,
                "minzoom": 0,
            }
        ],
    }

    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump(style_data, f)
        style_path = f.name

    try:
        app = MapApp(lat=35.0, lon=-40.0, zoom=3, style_path=style_path)

        assert snap_compare(
            app,
            terminal_size=(80, 24),
            run_before=wait_for_render,
        )
    finally:
        Path(style_path).unlink()


def test_custom_style_boundaries_only(snap_compare):
    """Test with boundaries-only style."""
    style_data = {
        "version": 1,
        "name": "boundaries",
        "background": 16,
        "layers": [
            {
                "id": "country-boundary",
                "source-layer": "boundary",
                "type": "line",
                "color": 231,
                "minzoom": 0,
                "filter": {"admin_level": 2, "maritime": 0},
            }
        ],
    }

    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump(style_data, f)
        style_path = f.name

    try:
        app = MapApp(lat=50.0, lon=10.0, zoom=4, style_path=style_path)

        assert snap_compare(
            app,
            terminal_size=(80, 24),
            run_before=wait_for_render,
        )
    finally:
        Path(style_path).unlink()


# --- Interaction tests ---


def test_keyboard_zoom(snap_compare):
    """Test keyboard zoom in/out."""
    app = MapApp(lat=50.0, lon=10.0, zoom=4)

    async def keyboard_zoom(pilot: Pilot) -> None:
        await wait_for_render(pilot)
        # Zoom in twice with keyboard
        await pilot.press("plus", "plus")
        await asyncio.sleep(1)
        await pilot.pause()

    assert snap_compare(
        app,
        terminal_size=(80, 24),
        run_before=keyboard_zoom,
    )


def test_keyboard_pan(snap_compare):
    """Test keyboard panning in all directions."""
    app = MapApp(lat=50.0, lon=10.0, zoom=5)

    async def keyboard_pan(pilot: Pilot) -> None:
        await wait_for_render(pilot)
        # Pan in all directions
        await pilot.press("up", "up", "right", "right", "down", "left")
        await asyncio.sleep(1)
        await pilot.pause()

    assert snap_compare(
        app,
        terminal_size=(80, 24),
        run_before=keyboard_pan,
    )


def test_vim_keys_pan(snap_compare):
    """Test vim-style keys for panning (hjkl)."""
    app = MapApp(lat=50.0, lon=10.0, zoom=5)

    async def vim_pan(pilot: Pilot) -> None:
        await wait_for_render(pilot)
        # Pan using vim keys
        await pilot.press("k", "k", "l", "l", "j", "h")
        await asyncio.sleep(1)
        await pilot.pause()

    assert snap_compare(
        app,
        terminal_size=(80, 24),
        run_before=vim_pan,
    )


# --- Edge cases ---


def test_max_zoom(snap_compare):
    """Test at maximum zoom level (14)."""
    app = MapApp(lat=41.0082, lon=28.9784, zoom=14)

    async def try_zoom_past_max(pilot: Pilot) -> None:
        await wait_for_render(pilot)
        # Try to zoom past max
        await pilot.press("plus", "plus", "plus")
        await asyncio.sleep(1)
        await pilot.pause()

    assert snap_compare(
        app,
        terminal_size=(80, 24),
        run_before=try_zoom_past_max,
    )


def test_min_zoom(snap_compare):
    """Test at minimum zoom level (0)."""
    app = MapApp(lat=0.0, lon=0.0, zoom=1)

    async def try_zoom_past_min(pilot: Pilot) -> None:
        await wait_for_render(pilot)
        # Try to zoom past min
        await pilot.press("minus", "minus", "minus", "minus")
        await asyncio.sleep(1)
        await pilot.pause()

    assert snap_compare(
        app,
        terminal_size=(80, 24),
        run_before=try_zoom_past_min,
    )
