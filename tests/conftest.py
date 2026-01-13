"""Pytest configuration for textual-map tests."""

import pytest


# Configure pytest-asyncio
pytest_plugins = ["pytest_asyncio"]


@pytest.fixture
def map_app():
    """Create a MapApp instance for testing."""
    from textual_map.cli import MapApp

    def _create_app(
        lat: float = 41.0082,
        lon: float = 28.9784,
        zoom: int = 10,
    ):
        return MapApp(lat=lat, lon=lon, zoom=zoom)

    return _create_app
