"""Shared types for textual-map."""

from dataclasses import dataclass
from typing import NamedTuple


class LatLon(NamedTuple):
    """Geographic coordinate (latitude, longitude)."""

    lat: float
    lon: float


class TileCoord(NamedTuple):
    """Tile coordinate (z, x, y)."""

    z: int
    x: int
    y: int


class PixelCoord(NamedTuple):
    """Pixel coordinate within viewport."""

    x: int
    y: int


@dataclass
class Viewport:
    """Viewport state for map rendering."""

    width: int  # Width in terminal characters
    height: int  # Height in terminal characters
    center: LatLon  # Center coordinate
    zoom: float  # Zoom level (0.0-14.0, fractional supported)

    @property
    def tile_zoom(self) -> int:
        """Integer zoom level for tile fetching."""
        return int(self.zoom)

    @property
    def zoom_scale(self) -> float:
        """Scale factor from fractional zoom (1.0 at integer zoom, up to 2.0)."""
        return 2 ** (self.zoom - int(self.zoom))

    @property
    def pixel_width(self) -> int:
        """Width in braille dots (2x terminal chars)."""
        return self.width * 2

    @property
    def pixel_height(self) -> int:
        """Height in braille dots (4x terminal chars)."""
        return self.height * 4


@dataclass
class TilePosition:
    """Tile with its position in viewport."""

    coord: TileCoord  # Tile z/x/y
    offset_x: float  # X offset in pixels from viewport origin
    offset_y: float  # Y offset in pixels from viewport origin
    size: float  # Tile size in pixels at current zoom
