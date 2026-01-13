"""Snapshot tests for textual-map application."""

import asyncio

from textual.pilot import Pilot

from textual_map.cli import MapApp
from textual_map.widget import MapWidget


async def wait_for_render(pilot: Pilot) -> None:
    """Wait for the map to render tiles."""
    # Give time for tiles to load and render
    await asyncio.sleep(2)
    # Process any pending events
    await pilot.pause()


def test_app_initial_load(snap_compare):
    """Test that the app loads and displays correctly."""
    app = MapApp(lat=41.0082, lon=28.9784, zoom=10)

    assert snap_compare(
        app,
        terminal_size=(80, 24),
        run_before=wait_for_render,
    )


def test_app_different_location(snap_compare):
    """Test app with a different location (New York)."""
    app = MapApp(lat=40.7128, lon=-74.0060, zoom=12)

    assert snap_compare(
        app,
        terminal_size=(80, 24),
        run_before=wait_for_render,
    )


def test_app_low_zoom(snap_compare):
    """Test app at low zoom level (continent view)."""
    app = MapApp(lat=0.0, lon=0.0, zoom=3)

    assert snap_compare(
        app,
        terminal_size=(80, 24),
        run_before=wait_for_render,
    )


def test_app_high_zoom(snap_compare):
    """Test app at high zoom level (street view)."""
    # Note: OpenFreeMap max zoom is 14
    app = MapApp(lat=41.0082, lon=28.9784, zoom=14)

    assert snap_compare(
        app,
        terminal_size=(80, 24),
        run_before=wait_for_render,
    )


async def pan_right(pilot: Pilot) -> None:
    """Pan the map right."""
    await wait_for_render(pilot)
    await pilot.press("right", "right", "right")
    await asyncio.sleep(1)
    await pilot.pause()


def test_app_after_pan(snap_compare):
    """Test app after panning."""
    app = MapApp(lat=41.0082, lon=28.9784, zoom=10)

    assert snap_compare(
        app,
        terminal_size=(80, 24),
        run_before=pan_right,
    )


async def zoom_in(pilot: Pilot) -> None:
    """Zoom in on the map."""
    await wait_for_render(pilot)
    await pilot.press("plus")
    await asyncio.sleep(1)
    await pilot.pause()


def test_app_after_zoom_in(snap_compare):
    """Test app after zooming in."""
    app = MapApp(lat=41.0082, lon=28.9784, zoom=10)

    assert snap_compare(
        app,
        terminal_size=(80, 24),
        run_before=zoom_in,
    )


def test_widget_standalone(snap_compare):
    """Test MapWidget as a standalone component."""
    from textual.app import App, ComposeResult

    class TestApp(App):
        CSS = "MapWidget { width: 100%; height: 100%; }"

        def compose(self) -> ComposeResult:
            yield MapWidget(center=(48.8566, 2.3522), zoom=12)  # Paris

    assert snap_compare(
        TestApp(),
        terminal_size=(80, 24),
        run_before=wait_for_render,
    )


def test_widget_focused(snap_compare):
    """Test MapWidget with focus (should show border)."""
    from textual.app import App, ComposeResult

    class TestApp(App):
        CSS = "MapWidget { width: 100%; height: 100%; }"

        def compose(self) -> ComposeResult:
            yield MapWidget(center=(51.5074, -0.1278), zoom=11, id="map")  # London

    async def focus_and_wait(pilot: Pilot) -> None:
        await wait_for_render(pilot)
        map_widget = pilot.app.query_one("#map", MapWidget)
        map_widget.focus()
        await pilot.pause()

    assert snap_compare(
        TestApp(),
        terminal_size=(80, 24),
        run_before=focus_and_wait,
    )


def test_large_terminal(snap_compare):
    """Test app in a larger terminal size."""
    app = MapApp(lat=41.0082, lon=28.9784, zoom=10)

    assert snap_compare(
        app,
        terminal_size=(120, 40),
        run_before=wait_for_render,
    )
