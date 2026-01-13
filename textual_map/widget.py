"""MapWidget: Textual widget for displaying interactive maps."""

from pathlib import Path

from textual.binding import Binding
from textual.events import (
    MouseDown,
    MouseMove,
    MouseScrollDown,
    MouseScrollUp,
    MouseUp,
    Resize,
)
from textual.reactive import reactive
from textual.strip import Strip
from textual.timer import Timer
from textual.widget import Widget

from textual_map.renderer import Renderer
from textual_map.style import MapStyle
from textual_map.tile import lat_lon_to_tile, tile_to_lat_lon


class MapWidget(Widget):
    """
    Interactive map widget for Textual applications.

    Displays vector map tiles rendered as braille characters.
    Supports keyboard and mouse navigation.

    Example:
        ```python
        from textual.app import App
        from textual_map import MapWidget

        class MyApp(App):
            def compose(self):
                yield MapWidget(
                    center=(41.0082, 28.9784),
                    zoom=12,
                )
        ```
    """

    can_focus = True

    BINDINGS = [
        Binding("up", "pan_up", "Pan up", show=False),
        Binding("down", "pan_down", "Pan down", show=False),
        Binding("left", "pan_left", "Pan left", show=False),
        Binding("right", "pan_right", "Pan right", show=False),
        Binding("k", "pan_up", "Pan up", show=False),
        Binding("j", "pan_down", "Pan down", show=False),
        Binding("h", "pan_left", "Pan left", show=False),
        Binding("l", "pan_right", "Pan right", show=False),
        Binding("plus", "zoom_in", "Zoom in", show=False),
        Binding("equal", "zoom_in", "Zoom in", show=False),
        Binding("minus", "zoom_out", "Zoom out", show=False),
    ]

    DEFAULT_CSS = """
    MapWidget {
        width: 100%;
        height: 100%;
    }
    MapWidget:focus {
        border: solid green;
    }
    """

    # Reactive properties
    center = reactive((0.0, 0.0))
    zoom = reactive(10.0)  # Float for granular zoom (0.25 increments)

    # Zoom increment for keyboard/scroll (smaller = smoother)
    ZOOM_INCREMENT = 0.25

    def __init__(
        self,
        center: tuple[float, float] = (0.0, 0.0),
        zoom: float = 10.0,
        style: MapStyle | None = None,
        style_path: Path | str | None = None,
        name: str | None = None,
        id: str | None = None,
        classes: str | None = None,
        disabled: bool = False,
    ):
        """
        Initialize map widget.

        Args:
            center: Initial center coordinate (lat, lon)
            zoom: Initial zoom level (0.0-14.0, fractional supported)
            style: Custom map style object (uses default if None)
            style_path: Path to custom JSON style file (alternative to style)
            name: Widget name
            id: Widget ID
            classes: CSS classes
            disabled: Whether widget is disabled
        """
        # Initialize these BEFORE super().__init__ to avoid reactive watcher issues
        self._renderer = Renderer(style=style, style_path=style_path)
        self._is_dragging = False
        self._drag_start: tuple[int, int] | None = None
        self._drag_center: tuple[float, float] | None = None
        self._render_timer: Timer | None = None
        self._initial_center = center
        self._initial_zoom = zoom

        super().__init__(name=name, id=id, classes=classes, disabled=disabled)

    def on_mount(self) -> None:
        """Handle widget mount."""
        # Set initial values after mount to avoid early reactive triggers
        self.center = self._initial_center
        self.zoom = self._initial_zoom

    def on_resize(self, event: Resize) -> None:
        """Handle resize events."""
        self._renderer.set_size(event.size.width, event.size.height)
        self._request_render()

    def render_line(self, y: int) -> Strip:
        """Render a single line of the map."""
        segments = self._renderer.get_line_segments(y)
        return Strip(segments)

    # Reactive watchers

    def watch_center(self, new_center: tuple[float, float]) -> None:
        """React to center changes."""
        self._request_render()

    def watch_zoom(self, new_zoom: float) -> None:
        """React to zoom changes."""
        # Clamp zoom to valid range (OpenFreeMap max is 14)
        self.zoom = max(0.0, min(14.0, new_zoom))
        self._request_render()

    # Actions

    def _pan(self, dx: int, dy: int) -> None:
        """Pan the map by dx, dy."""
        # Calculate movement in degrees based on zoom
        # At zoom 0, the whole world is one tile
        # Each zoom level halves the area
        scale = 360 / (2**self.zoom) * 0.1

        new_lat = self.center[0] - dy * scale
        new_lon = self.center[1] + dx * scale

        # Clamp latitude
        new_lat = max(-85.0511, min(85.0511, new_lat))
        # Wrap longitude
        new_lon = ((new_lon + 180) % 360) - 180

        self.center = (new_lat, new_lon)

    def action_pan_up(self) -> None:
        """Pan up."""
        self._pan(0, -1)

    def action_pan_down(self) -> None:
        """Pan down."""
        self._pan(0, 1)

    def action_pan_left(self) -> None:
        """Pan left."""
        self._pan(-1, 0)

    def action_pan_right(self) -> None:
        """Pan right."""
        self._pan(1, 0)

    def action_zoom_in(self) -> None:
        """Zoom in."""
        self.zoom = min(14.0, self.zoom + self.ZOOM_INCREMENT)

    def action_zoom_out(self) -> None:
        """Zoom out."""
        self.zoom = max(0.0, self.zoom - self.ZOOM_INCREMENT)

    # Mouse handling

    def on_mouse_down(self, event: MouseDown) -> None:
        """Handle mouse down for drag start."""
        self._is_dragging = True
        self._drag_start = (event.x, event.y)
        self._drag_center = self.center
        self.capture_mouse()

    def on_mouse_move(self, event: MouseMove) -> None:
        """Handle mouse move for dragging."""
        if (
            not self._is_dragging
            or self._drag_start is None
            or self._drag_center is None
        ):
            return

        dx = event.x - self._drag_start[0]
        dy = event.y - self._drag_start[1]

        # Convert pixel movement to lat/lon
        scale = 360 / (2**self.zoom) / 256

        new_lat = self._drag_center[0] + dy * scale * 4  # *4 for braille height
        new_lon = self._drag_center[1] - dx * scale * 2  # *2 for braille width

        # Clamp and wrap
        new_lat = max(-85.0511, min(85.0511, new_lat))
        new_lon = ((new_lon + 180) % 360) - 180

        self.center = (new_lat, new_lon)

    def on_mouse_up(self, event: MouseUp) -> None:
        """Handle mouse up for drag end."""
        self._is_dragging = False
        self._drag_start = None
        self._drag_center = None
        self.release_mouse()

    def on_mouse_scroll_down(self, event: MouseScrollDown) -> None:
        """Handle scroll down (zoom out) - zooms toward cursor."""
        self._zoom_to_cursor(event.x, event.y, -self.ZOOM_INCREMENT)

    def on_mouse_scroll_up(self, event: MouseScrollUp) -> None:
        """Handle scroll up (zoom in) - zooms toward cursor."""
        self._zoom_to_cursor(event.x, event.y, self.ZOOM_INCREMENT)

    def _zoom_to_cursor(self, cursor_x: int, cursor_y: int, zoom_delta: float) -> None:
        """Zoom in/out keeping the point under cursor fixed.

        Args:
            cursor_x: Cursor X in character cells
            cursor_y: Cursor Y in character cells
            zoom_delta: Zoom change (positive = zoom in)
        """
        # Convert cursor to braille dot coordinates
        screen_x = cursor_x * 2
        screen_y = cursor_y * 4

        # Get current viewport dimensions in braille dots
        pixel_width = self.size.width * 2
        pixel_height = self.size.height * 4

        if pixel_width == 0 or pixel_height == 0:
            return

        # Calculate cursor offset from center (in screen fraction, -0.5 to 0.5)
        offset_x = (screen_x - pixel_width / 2) / pixel_width
        offset_y = (screen_y - pixel_height / 2) / pixel_height

        # Current zoom and center
        old_zoom = self.zoom
        new_zoom = max(0.0, min(14.0, old_zoom + zoom_delta))

        if new_zoom == old_zoom:
            return

        # Get cursor position in tile coordinates at old zoom
        old_tile_x, old_tile_y = lat_lon_to_tile(
            self.center[0], self.center[1], int(old_zoom)
        )

        # Viewport size in tiles at old zoom
        tile_size_old = 256 * (2 ** (old_zoom - int(old_zoom)))
        tiles_wide_old = pixel_width / tile_size_old
        tiles_high_old = pixel_height / tile_size_old

        # Cursor position in tile coords (old zoom)
        cursor_tile_x = old_tile_x + offset_x * tiles_wide_old
        cursor_tile_y = old_tile_y + offset_y * tiles_high_old

        # Convert cursor to lat/lon (this point should stay under cursor)
        cursor_latlon = tile_to_lat_lon(cursor_tile_x, cursor_tile_y, int(old_zoom))

        # At new zoom, where should the center be so cursor_latlon stays at cursor?
        # cursor is at offset (offset_x, offset_y) from center in screen fraction
        new_tile_x, new_tile_y = lat_lon_to_tile(
            cursor_latlon.lat, cursor_latlon.lon, int(new_zoom)
        )

        # Viewport size in tiles at new zoom
        tile_size_new = 256 * (2 ** (new_zoom - int(new_zoom)))
        tiles_wide_new = pixel_width / tile_size_new
        tiles_high_new = pixel_height / tile_size_new

        # New center in tile coords: cursor_tile - offset * viewport_size
        new_center_tile_x = new_tile_x - offset_x * tiles_wide_new
        new_center_tile_y = new_tile_y - offset_y * tiles_high_new

        # Convert back to lat/lon
        new_center = tile_to_lat_lon(
            new_center_tile_x, new_center_tile_y, int(new_zoom)
        )

        # Clamp latitude
        new_lat = max(-85.0511, min(85.0511, new_center.lat))
        new_lon = ((new_center.lon + 180) % 360) - 180

        # Update zoom and center together
        self.zoom = new_zoom
        self.center = (new_lat, new_lon)

    # Rendering

    # Short debounce for responsive feel (renders after brief pause)
    RENDER_DEBOUNCE = 0.03  # 30ms debounce

    def _request_render(self) -> None:
        """Request a map render with short debounce."""
        # Cancel any pending render
        if self._render_timer is not None:
            self._render_timer.stop()
            self._render_timer = None

        # Schedule render after short debounce
        self._render_timer = self.set_timer(
            self.RENDER_DEBOUNCE, self._do_render_callback
        )

    def _do_render_callback(self) -> None:
        """Timer callback - starts async render."""
        self._render_timer = None
        self.run_worker(self._do_render())

    async def _do_render(self) -> None:
        """Perform the actual render."""
        if self.size.width == 0 or self.size.height == 0:
            return

        # Ensure renderer has correct size
        self._renderer.set_size(self.size.width, self.size.height)

        # Draw the map
        await self._renderer.draw(self.center, self.zoom)

        # Refresh display
        self.refresh()

    async def _on_unmount(self) -> None:
        """Clean up on unmount."""
        await self._renderer.close()
