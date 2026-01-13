"""TileSource: Tile fetching, caching, and coordinate math."""

import math
from pathlib import Path

import httpx
from diskcache import Cache
from platformdirs import user_cache_dir

from textual_map.types import LatLon, TileCoord, TilePosition, Viewport


# OpenFreeMap TileJSON URL (contains actual tile URL)
TILEJSON_URL = "https://tiles.openfreemap.org/planet"

# Tile size in pixels (standard for vector tiles)
TILE_SIZE = 4096  # MVT extent

# Cache configuration
CACHE_DIR = Path(user_cache_dir("textual-map")) / "tiles"
CACHE_SIZE_LIMIT = 500 * 1024 * 1024  # 500MB


class TileSource:
    """
    Handles tile fetching, caching, and coordinate transformations.

    Uses OpenFreeMap vector tiles with diskcache for persistence.
    """

    def __init__(self, cache_dir: Path | None = None):
        """
        Initialize tile source.

        Args:
            cache_dir: Optional custom cache directory
        """
        self.cache_dir = cache_dir or CACHE_DIR
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache = Cache(
            str(self.cache_dir),
            size_limit=CACHE_SIZE_LIMIT,
        )
        self._client: httpx.AsyncClient | None = None
        self._tile_url_template: str | None = None

    async def _ensure_tile_url(self) -> str | None:
        """Fetch TileJSON to get current tile URL template."""
        if self._tile_url_template:
            return self._tile_url_template

        if self._client is None:
            self._client = httpx.AsyncClient(timeout=30.0)

        try:
            response = await self._client.get(TILEJSON_URL)
            response.raise_for_status()
            tilejson = response.json()
            tiles = tilejson.get("tiles", [])
            if tiles:
                self._tile_url_template = tiles[0]
                return self._tile_url_template
        except Exception:
            pass

        return None

    async def get_tile(self, coord: TileCoord) -> bytes | None:
        """
        Get tile data, from cache or network.

        Args:
            coord: Tile coordinate (z, x, y)

        Returns:
            Raw MVT tile bytes, or None if fetch failed
        """
        cache_key = f"{coord.z}/{coord.x}/{coord.y}"

        # Check cache first
        cached = self.cache.get(cache_key)
        if cached is not None:
            return cached

        # Fetch from network
        tile_data = await self._fetch_tile(coord)

        if tile_data:
            # Cache with zoom level tag
            self.cache.set(cache_key, tile_data, tag=f"z{coord.z}")

        return tile_data

    async def _fetch_tile(self, coord: TileCoord) -> bytes | None:
        """Fetch tile from OpenFreeMap."""
        url_template = await self._ensure_tile_url()
        if not url_template:
            return None

        if self._client is None:
            self._client = httpx.AsyncClient(timeout=30.0)

        # Replace {z}, {x}, {y} in template
        url = url_template.replace("{z}", str(coord.z))
        url = url.replace("{x}", str(coord.x))
        url = url.replace("{y}", str(coord.y))

        try:
            response = await self._client.get(url)
            response.raise_for_status()
            return response.content
        except httpx.HTTPError:
            return None

    async def close(self) -> None:
        """Close HTTP client."""
        if self._client:
            await self._client.aclose()
            self._client = None

    def clear_cache(self, zoom: int | None = None) -> None:
        """
        Clear cached tiles.

        Args:
            zoom: If specified, only clear tiles at this zoom level
        """
        if zoom is not None:
            self.cache.evict(tag=f"z{zoom}")
        else:
            self.cache.clear()


# Coordinate transformation functions


def lat_lon_to_tile(lat: float, lon: float, zoom: int) -> tuple[float, float]:
    """
    Convert lat/lon to tile coordinates (can be fractional).

    Uses Web Mercator projection (EPSG:3857).

    Args:
        lat: Latitude in degrees
        lon: Longitude in degrees
        zoom: Zoom level (0-18)

    Returns:
        (tile_x, tile_y) as floats
    """
    n = 2**zoom

    # Clamp latitude to valid Mercator range
    lat = max(-85.0511, min(85.0511, lat))

    tile_x = (lon + 180.0) / 360.0 * n

    lat_rad = math.radians(lat)
    tile_y = (1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n

    return tile_x, tile_y


def tile_to_lat_lon(tile_x: float, tile_y: float, zoom: int) -> LatLon:
    """
    Convert tile coordinates to lat/lon.

    Args:
        tile_x: Tile X coordinate (can be fractional)
        tile_y: Tile Y coordinate (can be fractional)
        zoom: Zoom level

    Returns:
        LatLon coordinate
    """
    n = 2**zoom

    lon = tile_x / n * 360.0 - 180.0
    lat_rad = math.atan(math.sinh(math.pi * (1 - 2 * tile_y / n)))
    lat = math.degrees(lat_rad)

    return LatLon(lat, lon)


def get_visible_tiles(viewport: Viewport) -> list[TilePosition]:
    """
    Calculate which tiles are visible in the viewport.

    Supports fractional zoom: uses integer zoom for tile fetching,
    fractional part scales tile size for smooth zoom transitions.

    Args:
        viewport: Current viewport state

    Returns:
        List of TilePosition objects for visible tiles
    """
    # Use integer zoom for tile coordinates
    tile_zoom = viewport.tile_zoom
    zoom_scale = viewport.zoom_scale

    # Get center in tile coordinates at the integer zoom level
    center_tile_x, center_tile_y = lat_lon_to_tile(
        viewport.center.lat,
        viewport.center.lon,
        tile_zoom,
    )

    # Base tile size scaled by fractional zoom
    # zoom_scale is 1.0 at integer zoom, up to 2.0 at next integer
    base_tile_size = 256
    tile_pixel_size = base_tile_size * zoom_scale

    # Calculate how many tiles we need at this scaled size
    half_width = viewport.pixel_width / 2 / tile_pixel_size
    half_height = viewport.pixel_height / 2 / tile_pixel_size

    # Expand to cover viewport with margin
    min_tile_x = int(center_tile_x - half_width - 1)
    max_tile_x = int(center_tile_x + half_width + 1)
    min_tile_y = int(center_tile_y - half_height - 1)
    max_tile_y = int(center_tile_y + half_height + 1)

    # Clamp to valid tile range
    n = 2**tile_zoom
    min_tile_x = max(0, min_tile_x)
    max_tile_x = min(n - 1, max_tile_x)
    min_tile_y = max(0, min_tile_y)
    max_tile_y = min(n - 1, max_tile_y)

    tiles = []
    for ty in range(min_tile_y, max_tile_y + 1):
        for tx in range(min_tile_x, max_tile_x + 1):
            # Calculate offset from viewport center using scaled tile size
            offset_x = (tx - center_tile_x) * tile_pixel_size + viewport.pixel_width / 2
            offset_y = (
                ty - center_tile_y
            ) * tile_pixel_size + viewport.pixel_height / 2

            tiles.append(
                TilePosition(
                    coord=TileCoord(tile_zoom, tx, ty),
                    offset_x=offset_x,
                    offset_y=offset_y,
                    size=tile_pixel_size,
                )
            )

    return tiles


def screen_to_lat_lon(
    screen_x: int,
    screen_y: int,
    viewport: Viewport,
) -> LatLon:
    """
    Convert screen coordinates to lat/lon.

    Args:
        screen_x: X position in braille dots
        screen_y: Y position in braille dots
        viewport: Current viewport state

    Returns:
        LatLon coordinate at that screen position
    """
    tile_zoom = viewport.tile_zoom
    zoom_scale = viewport.zoom_scale

    # Get center in tile coordinates
    center_tile_x, center_tile_y = lat_lon_to_tile(
        viewport.center.lat,
        viewport.center.lon,
        tile_zoom,
    )

    # Scale factor (braille dots per tile) with zoom scale
    tile_pixel_size = 256 * zoom_scale

    # Calculate offset from center in tiles
    dx = (screen_x - viewport.pixel_width / 2) / tile_pixel_size
    dy = (screen_y - viewport.pixel_height / 2) / tile_pixel_size

    # Convert back to lat/lon
    return tile_to_lat_lon(
        center_tile_x + dx,
        center_tile_y + dy,
        tile_zoom,
    )
