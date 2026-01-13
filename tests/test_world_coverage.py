"""Test world coverage at low zoom levels."""

import asyncio
from textual.pilot import Pilot
from textual_map.cli import MapApp


async def wait_for_render(pilot: Pilot) -> None:
    """Wait for the map to render."""
    await asyncio.sleep(2)
    await pilot.pause()


def test_zoom1_atlantic(snap_compare):
    """Zoom 1: Atlantic view (Americas + Europe/Africa visible)."""
    app = MapApp(lat=30.0, lon=-40.0, zoom=1)
    assert snap_compare(app, terminal_size=(100, 30), run_before=wait_for_render)


def test_zoom1_pacific(snap_compare):
    """Zoom 1: Pacific view (Asia + Australia visible)."""
    app = MapApp(lat=0.0, lon=150.0, zoom=1)
    assert snap_compare(app, terminal_size=(100, 30), run_before=wait_for_render)


def test_zoom2_europe(snap_compare):
    """Zoom 2: Europe centered."""
    app = MapApp(lat=50.0, lon=10.0, zoom=2)
    assert snap_compare(app, terminal_size=(100, 30), run_before=wait_for_render)


def test_zoom2_north_america(snap_compare):
    """Zoom 2: North America centered."""
    app = MapApp(lat=40.0, lon=-100.0, zoom=2)
    assert snap_compare(app, terminal_size=(100, 30), run_before=wait_for_render)


def test_zoom2_south_america(snap_compare):
    """Zoom 2: South America centered."""
    app = MapApp(lat=-15.0, lon=-60.0, zoom=2)
    assert snap_compare(app, terminal_size=(100, 30), run_before=wait_for_render)


def test_zoom2_africa(snap_compare):
    """Zoom 2: Africa centered."""
    app = MapApp(lat=5.0, lon=20.0, zoom=2)
    assert snap_compare(app, terminal_size=(100, 30), run_before=wait_for_render)


def test_zoom2_asia(snap_compare):
    """Zoom 2: Asia centered."""
    app = MapApp(lat=35.0, lon=100.0, zoom=2)
    assert snap_compare(app, terminal_size=(100, 30), run_before=wait_for_render)


def test_zoom2_australia(snap_compare):
    """Zoom 2: Australia centered."""
    app = MapApp(lat=-25.0, lon=135.0, zoom=2)
    assert snap_compare(app, terminal_size=(100, 30), run_before=wait_for_render)
