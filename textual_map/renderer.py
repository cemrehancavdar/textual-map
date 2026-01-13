"""Renderer: MVT tile parsing and feature rendering."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from typing import Any

import mapbox_vector_tile
from rich.segment import Segment

from textual_map.canvas import Canvas
from textual_map.labels import LabelBuffer
from textual_map.style import (
    DRAW_ORDER,
    LABEL_LAYERS,
    LayerStyle,
    MapStyle,
    create_default_style,
)
from textual_map.tile import TileSource, get_visible_tiles
from textual_map.types import LatLon, TilePosition, Viewport

# Thread pool for CPU-bound MVT decoding
_decode_executor = ThreadPoolExecutor(max_workers=4)


@lru_cache(maxsize=128)
def _decode_tile_cached(tile_bytes: bytes) -> dict[str, Any]:
    """Decode MVT tile with LRU cache (128 tiles)."""
    return mapbox_vector_tile.decode(tile_bytes)


class Renderer:
    """
    Orchestrates tile fetching, parsing, and rendering to canvas.

    Pipeline:
    1. Calculate visible tiles from viewport
    2. Fetch tiles (parallel async, from cache or network)
    3. Parse MVT tiles
    4. Render features to canvas by layer
    5. Render labels with collision detection
    """

    def __init__(self, style: MapStyle | None = None):
        """
        Initialize renderer.

        Args:
            style: Map style (uses default if None)
        """
        self.style = style or create_default_style()
        self.tile_source = TileSource()

        self._canvas: Canvas | None = None
        self._label_buffer: LabelBuffer | None = None
        self._viewport: Viewport | None = None

    def set_size(self, char_width: int, char_height: int) -> None:
        """
        Set viewport size.

        Args:
            char_width: Width in terminal characters
            char_height: Height in terminal characters
        """
        self._char_width = char_width
        self._char_height = char_height
        # Initialize canvas if not exists
        if self._canvas is None:
            self._canvas = Canvas(char_width, char_height)
            self._label_buffer = LabelBuffer(char_width, char_height)

    async def draw(self, center: tuple[float, float], zoom: float) -> None:
        """
        Render map at given position.

        Uses double-buffering to prevent flicker: renders to a new canvas,
        then swaps it in only when complete.

        Args:
            center: (lat, lon) center coordinate
            zoom: Zoom level (0.0-14.0, fractional supported)
        """
        if not hasattr(self, "_char_width"):
            return

        # Create new canvas for this render (double-buffer)
        new_canvas = Canvas(self._char_width, self._char_height)
        new_labels = LabelBuffer(self._char_width, self._char_height)

        # Update viewport
        self._viewport = Viewport(
            width=self._char_width,
            height=self._char_height,
            center=LatLon(center[0], center[1]),
            zoom=zoom,
        )

        # Set background on new canvas
        new_canvas.set_background(self.style.background)

        # Get visible tiles
        tiles = get_visible_tiles(self._viewport)

        # Fetch all tiles in parallel
        tile_data = await self._fetch_tiles(tiles)

        # Parse and render to new canvas (sets self._canvas when complete)
        await self._render_tiles(tiles, tile_data, new_canvas, new_labels)

    async def _fetch_tiles(
        self,
        tiles: list[TilePosition],
    ) -> dict[tuple[int, int, int], bytes | None]:
        """Fetch all tiles in parallel."""

        async def fetch_one(
            tile: TilePosition,
        ) -> tuple[tuple[int, int, int], bytes | None]:
            data = await self.tile_source.get_tile(tile.coord)
            return (tile.coord.z, tile.coord.x, tile.coord.y), data

        results = await asyncio.gather(*[fetch_one(t) for t in tiles])
        return dict(results)

    async def _render_tiles(
        self,
        tiles: list[TilePosition],
        tile_data: dict[tuple[int, int, int], bytes | None],
        canvas: Canvas,
        label_buffer: LabelBuffer,
    ) -> None:
        """Parse and render all tiles to the given canvas."""
        if self._viewport is None:
            return

        # Use provided canvas for rendering
        self._canvas = canvas
        self._label_buffer = label_buffer

        # Collect features from all tiles by layer
        features_by_layer: dict[str, list[tuple[Any, TilePosition]]] = {}
        labels_by_layer: dict[str, list[tuple[Any, TilePosition]]] = {}

        # Decode all tiles in parallel using thread pool
        loop = asyncio.get_event_loop()
        decode_tasks = []
        tiles_with_data = []

        for tile in tiles:
            key = (tile.coord.z, tile.coord.x, tile.coord.y)
            data = tile_data.get(key)
            if data:
                tiles_with_data.append(tile)
                decode_tasks.append(
                    loop.run_in_executor(_decode_executor, _decode_tile_cached, data)
                )

        # Wait for all decodes to complete
        decoded_results = await asyncio.gather(*decode_tasks, return_exceptions=True)

        for tile, decoded in zip(tiles_with_data, decoded_results):
            if isinstance(decoded, BaseException):
                continue

            decoded_dict: dict[str, Any] = decoded  # type: ignore[assignment]
            for layer_name, layer_data in decoded_dict.items():
                features = layer_data.get("features", [])

                if layer_name in LABEL_LAYERS:
                    if layer_name not in labels_by_layer:
                        labels_by_layer[layer_name] = []
                    for feature in features:
                        labels_by_layer[layer_name].append((feature, tile))
                else:
                    if layer_name not in features_by_layer:
                        features_by_layer[layer_name] = []
                    for feature in features:
                        features_by_layer[layer_name].append((feature, tile))

        # Render geometry layers in order
        current_zoom = self._viewport.zoom

        for layer_name in DRAW_ORDER:
            if layer_name not in features_by_layer:
                continue

            layer_style = self.style.get_layer_style(layer_name)
            if layer_style is None:
                continue

            # Skip if outside zoom range
            if (
                current_zoom < layer_style.min_zoom
                or current_zoom > layer_style.max_zoom
            ):
                continue

            for feature, tile in features_by_layer[layer_name]:
                self._render_feature(feature, tile, layer_style)

        # Render labels last
        for layer_name in LABEL_LAYERS:
            if layer_name not in labels_by_layer:
                continue

            layer_style = self.style.get_layer_style(layer_name)
            if layer_style is None:
                continue

            # Skip if outside zoom range
            if (
                current_zoom < layer_style.min_zoom
                or current_zoom > layer_style.max_zoom
            ):
                continue

            for feature, tile in labels_by_layer[layer_name]:
                self._render_label(feature, tile, layer_style)

    def _render_feature(
        self,
        feature: dict[str, Any],
        tile: TilePosition,
        style: LayerStyle,
    ) -> None:
        """Render a single feature to canvas."""
        if self._canvas is None:
            return

        geometry = feature.get("geometry")
        if not geometry:
            return

        geom_type = geometry.get("type")
        coords = geometry.get("coordinates", [])

        if geom_type == "Polygon":
            self._render_polygon(coords, tile, style)
        elif geom_type == "MultiPolygon":
            for polygon in coords:
                self._render_polygon(polygon, tile, style)
        elif geom_type == "LineString":
            self._render_linestring(coords, tile, style)
        elif geom_type == "MultiLineString":
            for line in coords:
                self._render_linestring(line, tile, style)
        elif geom_type == "Point":
            self._render_point(coords, tile, style)
        elif geom_type == "MultiPoint":
            for point in coords:
                self._render_point(point, tile, style)

    def _render_polygon(
        self,
        coords: list[list[list[float]]],
        tile: TilePosition,
        style: LayerStyle,
    ) -> None:
        """Render a polygon."""
        if self._canvas is None:
            return

        rings = []
        for ring in coords:
            points = [self._tile_to_screen(x, y, tile) for x, y in ring]
            rings.append(points)

        if rings:
            self._canvas.polygon(rings, style.color)

    def _render_linestring(
        self,
        coords: list[list[float]],
        tile: TilePosition,
        style: LayerStyle,
    ) -> None:
        """Render a linestring."""
        if self._canvas is None:
            return

        width = max(1, int(style.width))
        points = [self._tile_to_screen(x, y, tile) for x, y in coords]

        if len(points) >= 2:
            self._canvas.polyline(points, style.color, width)

    def _render_point(
        self,
        coords: list[float],
        tile: TilePosition,
        style: LayerStyle,
    ) -> None:
        """Render a point."""
        if self._canvas is None:
            return

        x, y = self._tile_to_screen(coords[0], coords[1], tile)
        self._canvas.pixel(x, y, style.color)

    def _render_label(
        self,
        feature: dict[str, Any],
        tile: TilePosition,
        style: LayerStyle,
    ) -> None:
        """Render a label with collision detection."""
        if self._canvas is None or self._label_buffer is None:
            return

        properties = feature.get("properties", {})
        text = properties.get("name") or properties.get("name_en")

        if not text:
            return

        geometry = feature.get("geometry")
        if not geometry:
            return

        coords = geometry.get("coordinates", [])
        geom_type = geometry.get("type")

        # Get center point for label
        if geom_type == "Point":
            px, py = coords[0], coords[1]
        elif geom_type in ("LineString", "MultiLineString"):
            # Use midpoint of line
            if geom_type == "MultiLineString":
                coords = coords[0] if coords else []
            if coords:
                mid_idx = len(coords) // 2
                px, py = coords[mid_idx]
            else:
                return
        elif geom_type in ("Polygon", "MultiPolygon"):
            # Use centroid approximation
            if geom_type == "MultiPolygon":
                coords = coords[0] if coords else [[]]
            ring = coords[0] if coords else []
            if ring:
                px = sum(p[0] for p in ring) / len(ring)
                py = sum(p[1] for p in ring) / len(ring)
            else:
                return
        else:
            return

        screen_x, screen_y = self._tile_to_screen(px, py, tile)

        # Convert to char coordinates
        char_x = screen_x // 2
        char_y = screen_y // 4

        # Try to place label
        result = self._label_buffer.try_place_with_offset(
            text, char_x, char_y, margin=1
        )

        if result:
            # Draw the label
            label_x, label_y = result
            self._canvas.text(text, label_x * 2, label_y * 4, style.color)

    def _tile_to_screen(
        self,
        tile_x: float,
        tile_y: float,
        tile: TilePosition,
    ) -> tuple[int, int]:
        """Convert tile-local coordinates to screen coordinates."""
        # MVT coordinates are typically 0-4096 (extent)
        # MVT has Y=0 at bottom, Y increases upward
        # Screen has Y=0 at top, Y increases downward
        # So we need to flip Y: screen_y = extent - tile_y
        extent = 4096
        scale = tile.size / extent

        screen_x = int(tile.offset_x + tile_x * scale)
        screen_y = int(tile.offset_y + (extent - tile_y) * scale)

        return screen_x, screen_y

    def get_line_segments(self, char_y: int) -> list[Segment]:
        """Get Rich Segments for a terminal line."""
        if self._canvas is None:
            return []
        return self._canvas.get_line_segments(char_y)

    async def close(self) -> None:
        """Clean up resources."""
        await self.tile_source.close()
