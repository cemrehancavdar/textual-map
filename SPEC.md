# textual-map

A terminal map widget and library for Textual, inspired by mapscii.

## License

MIT License

## Overview

textual-map provides:
1. **`MapWidget`** - An embeddable Textual widget for displaying interactive maps
2. **`textual-map` CLI** - A standalone terminal map viewer application

## Data Source

- **Provider**: OpenFreeMap (free, no API key required)
- **Tile Format**: Mapbox Vector Tiles (MVT/protobuf)
- **URL Pattern**: `https://tiles.openfreemap.org/stable/{z}/{x}/{y}`
- **Schema**: OpenMapTiles

## Architecture

```
textual_map/
├── __init__.py           # Public API exports
├── widget.py             # MapWidget (Textual widget using Line API)
├── tile.py               # TileSource: fetching, caching, coordinate math
├── braille.py            # BrailleBuffer: pixel buffer → braille conversion
├── canvas.py             # Canvas: drawing primitives (line, polygon, text)
├── renderer.py           # Renderer: MVT features → Canvas
├── style.py              # Map style definitions (colors per layer)
├── labels.py             # LabelBuffer: collision detection for text
├── types.py              # Shared types (LatLon, TileCoord, Viewport, etc.)
└── cli.py                # Standalone CLI app entry point
```

## Canvas Implementation Strategy

### Why Custom Implementation?

**Evaluated alternatives:**

| Library | License | Colors | Fill | Verdict |
|---------|---------|--------|------|---------|
| `drawille` | AGPL-3.0 | No | No | Copyleft license, no colors |
| `mapscii` (JS) | MIT | Yes | Yes | Reference implementation |

**Decision**: Custom implementation inspired by mapscii's architecture.

**Reasons:**
1. `drawille` has AGPL license (copyleft) - incompatible with MIT library
2. `drawille` has no color support - essential for map rendering
3. `drawille` uses sparse dict storage - inefficient for dense map data
4. No other Python braille library with color support exists

### Implementation Approach

**Inspired by mapscii's structure:**
- `BrailleBuffer` - Low-level pixel buffer with color support
- `Canvas` - Drawing primitives that use BrailleBuffer

**Key differences from mapscii:**
- Output as Rich `Segment` objects (not ANSI strings) for Textual integration
- Use `Style` objects for colors instead of raw escape codes

### Reference: mapscii Architecture

```
mapscii (JS)                    textual-map (Python)
─────────────────────────────────────────────────────
BrailleBuffer.js      →         braille.py
  - pixelBuffer                   - pixels (bytearray)
  - foregroundBuffer              - foreground (list)
  - backgroundBuffer              - background (list)
  - charBuffer                    - chars (list)
  - frame() → string              - get_line_segments() → Segment[]

Canvas.js             →         canvas.py
  - polyline()                    - polyline()
  - polygon()                     - polygon()
  - line()                        - line()
  - text()                        - text()
```

## Core Components

### 1. BrailleBuffer (`braille.py`)

Manages pixel-to-braille conversion with color support.

```
Terminal cell = 2x4 dots (8 bits per character)

Bit positions:        Braille dots:
[0] [3]               ⠁ ⠈
[1] [4]               ⠂ ⠐
[2] [5]               ⠄ ⠠
[6] [7]               ⡀ ⢀

Unicode: 0x2800 + byte_value
Example: 0x2800 + 255 = ⣿ (all dots)
```

**Buffers:**
- `pixel_buffer` - Which dots are set (8 bits per cell)
- `foreground_buffer` - Foreground color per cell (xterm-256)
- `background_buffer` - Background color per cell
- `char_buffer` - Text labels (override braille)

**Key methods:**
- `set_pixel(x, y, color)` - Set a single dot
- `get_line_segments(y)` - Return Rich Segments for a line
- `clear()` - Reset all buffers

**Implementation:**
```python
from rich.segment import Segment
from rich.style import Style

class BrailleBuffer:
    """Dense braille buffer with color support."""
    
    PIXEL_MAP = ((0x01, 0x08), (0x02, 0x10), (0x04, 0x20), (0x40, 0x80))
    BRAILLE_OFFSET = 0x2800
    
    def __init__(self, width: int, height: int):
        """
        Args:
            width: Width in braille dots (2x terminal chars)
            height: Height in braille dots (4x terminal chars)
        """
        self.width = width
        self.height = height
        self.char_width = width // 2
        self.char_height = height // 4
        
        size = self.char_width * self.char_height
        self.pixels = bytearray(size)       # 8 bits per cell
        self.foreground = [0] * size        # xterm-256 color
        self.background = [0] * size        # xterm-256 color
        self.chars: list[str | None] = [None] * size  # text overrides
    
    def set_pixel(self, x: int, y: int, color: int = 7) -> None:
        """Set a braille dot with color."""
        if not (0 <= x < self.width and 0 <= y < self.height):
            return
        idx = (x // 2) + (y // 4) * self.char_width
        mask = self.PIXEL_MAP[y % 4][x % 2]
        self.pixels[idx] |= mask
        self.foreground[idx] = color
    
    def set_char(self, char: str, x: int, y: int, color: int) -> None:
        """Set a character (overrides braille at this position)."""
        if not (0 <= x < self.width and 0 <= y < self.height):
            return
        idx = (x // 2) + (y // 4) * self.char_width
        self.chars[idx] = char
        self.foreground[idx] = color
    
    def get_line_segments(self, char_y: int) -> list[Segment]:
        """Return Rich Segments for a single terminal line."""
        segments = []
        for char_x in range(self.char_width):
            idx = char_x + char_y * self.char_width
            
            char = self.chars[idx]
            if char is None:
                char = chr(self.BRAILLE_OFFSET + self.pixels[idx])
            
            fg = self.foreground[idx]
            bg = self.background[idx]
            style = Style(
                color=f"color({fg})" if fg else None,
                bgcolor=f"color({bg})" if bg else None
            )
            segments.append(Segment(char, style))
        
        return segments
    
    def clear(self) -> None:
        """Reset all buffers."""
        for i in range(len(self.pixels)):
            self.pixels[i] = 0
            self.foreground[i] = 0
            self.background[i] = 0
            self.chars[i] = None
```

**Color conversion (hex to xterm-256):**
```python
def hex_to_xterm256(hex_color: str) -> int:
    """Convert #RRGGBB to closest xterm-256 color code."""
    r = int(hex_color[1:3], 16)
    g = int(hex_color[3:5], 16)
    b = int(hex_color[5:7], 16)
    
    # Grayscale ramp (232-255)
    if r == g == b:
        if r < 8:
            return 16
        if r > 248:
            return 231
        return round((r - 8) / 247 * 24) + 232
    
    # 6x6x6 color cube (16-231)
    return 16 + 36 * round(r / 255 * 5) + 6 * round(g / 255 * 5) + round(b / 255 * 5)
```

### 2. Canvas (`canvas.py`)

Drawing primitives on top of BrailleBuffer.

**Methods:**
- `line(x0, y0, x1, y1, color, width)` - Bresenham line with variable width
- `polyline(points, color, width)` - Connected line segments
- `polygon(rings, color)` - Filled polygon via earcut triangulation
- `text(string, x, y, color)` - Text label

**Algorithms:**
- Lines: Bresenham's algorithm (with thickness support)
- Polygons: Earcut triangulation → filled triangles via scanline

**Implementation:**
```python
from mapbox_earcut import triangulate_float32

class Canvas:
    """Drawing primitives using BrailleBuffer."""
    
    def __init__(self, char_width: int, char_height: int):
        """
        Args:
            char_width: Width in terminal characters
            char_height: Height in terminal characters
        """
        self.width = char_width * 2      # braille dot width
        self.height = char_height * 4    # braille dot height
        self.buffer = BrailleBuffer(self.width, self.height)
    
    def clear(self) -> None:
        self.buffer.clear()
    
    def set_background(self, color: int) -> None:
        """Set global background color."""
        for i in range(len(self.buffer.background)):
            self.buffer.background[i] = color
    
    def line(self, x0: int, y0: int, x1: int, y1: int, color: int, width: int = 1) -> None:
        """Draw line using Bresenham's algorithm."""
        for x, y in self._bresenham(x0, y0, x1, y1):
            if width <= 1:
                self.buffer.set_pixel(x, y, color)
            else:
                # Draw perpendicular pixels for thickness
                self._thick_pixel(x, y, color, width)
    
    def polyline(self, points: list[tuple[int, int]], color: int, width: int = 1) -> None:
        """Draw connected line segments."""
        for i in range(1, len(points)):
            x0, y0 = points[i - 1]
            x1, y1 = points[i]
            self.line(x0, y0, x1, y1, color, width)
    
    def polygon(self, rings: list[list[tuple[int, int]]], color: int) -> None:
        """Draw filled polygon using earcut triangulation."""
        # Flatten rings to vertices array
        vertices = []
        holes = []
        for i, ring in enumerate(rings):
            if i > 0:
                holes.append(len(vertices) // 2)
            for x, y in ring:
                vertices.extend([x, y])
        
        if len(vertices) < 6:  # Need at least 3 points
            return
        
        # Triangulate (mapbox_earcut API)
        import numpy as np
        verts = np.array(vertices, dtype=np.float32).reshape(-1, 2)
        rings_arr = np.array([0] + holes + [len(vertices) // 2], dtype=np.uint32)
        triangles = triangulate_float32(verts, rings_arr)
        
        # Fill each triangle
        for i in range(0, len(triangles), 3):
            p0 = (vertices[triangles[i] * 2], vertices[triangles[i] * 2 + 1])
            p1 = (vertices[triangles[i + 1] * 2], vertices[triangles[i + 1] * 2 + 1])
            p2 = (vertices[triangles[i + 2] * 2], vertices[triangles[i + 2] * 2 + 1])
            self._fill_triangle(p0, p1, p2, color)
    
    def text(self, text: str, x: int, y: int, color: int) -> None:
        """Draw text label (each char takes 2 dot columns)."""
        for i, char in enumerate(text):
            self.buffer.set_char(char, x + i * 2, y, color)
    
    def _bresenham(self, x0: int, y0: int, x1: int, y1: int):
        """Generate points along a line."""
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy
        
        while True:
            yield x0, y0
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 > -dy:
                err -= dy
                x0 += sx
            if e2 < dx:
                err += dx
                y0 += sy
    
    def _fill_triangle(self, p0, p1, p2, color: int) -> None:
        """Fill triangle using scanline algorithm."""
        # Get all edge points
        edges = list(self._bresenham(p0[0], p0[1], p1[0], p1[1]))
        edges.extend(self._bresenham(p1[0], p1[1], p2[0], p2[1]))
        edges.extend(self._bresenham(p2[0], p2[1], p0[0], p0[1]))
        
        # Sort by y, then x
        edges.sort(key=lambda p: (p[1], p[0]))
        
        # Fill horizontal spans
        i = 0
        while i < len(edges):
            y = edges[i][1]
            row_points = []
            while i < len(edges) and edges[i][1] == y:
                row_points.append(edges[i][0])
                i += 1
            
            if len(row_points) >= 2:
                min_x = min(row_points)
                max_x = max(row_points)
                for x in range(min_x, max_x + 1):
                    self.buffer.set_pixel(x, y, color)
    
    def get_line_segments(self, char_y: int) -> list:
        """Get Rich Segments for a terminal line."""
        return self.buffer.get_line_segments(char_y)
```

### 3. TileSource (`tile.py`)

Handles tile fetching, caching, and coordinate math.

**Coordinate math:**
- `lat_lon_to_tile(lat, lon, zoom)` → (x, y) tile coordinates
- `tile_to_lat_lon(x, y, zoom)` → (lat, lon) of tile corner
- `pixels_to_lat_lon(px, py, zoom)` → precise lat/lon

**Caching with diskcache:**
```python
from diskcache import Cache

cache = Cache(
    directory="~/.cache/textual-map/tiles",
    size_limit=500 * 1024 * 1024,  # 500MB
    eviction_policy="least-recently-used"
)

# Store with zoom tag for selective purge
cache.set(f"{z}/{x}/{y}", tile_bytes, tag=f"z{z}")
```

**Async fetching:**
```python
async def fetch_tile(z, x, y) -> bytes:
    url = f"https://tiles.openfreemap.org/stable/{z}/{x}/{y}"
    async with httpx.AsyncClient() as client:
        response = await client.get(url)
        return response.content
```

### 4. Renderer (`renderer.py`)

Orchestrates MVT parsing and feature rendering.

**Pipeline:**
1. Calculate visible tiles from viewport
2. Fetch tiles (parallel async, from cache or network)
3. Parse MVT with `mapbox-vector-tile`
4. For each layer in draw order:
   - Filter features by viewport (tile-level culling)
   - Apply style rules
   - Draw to canvas
5. Render labels with collision detection

**Draw order (zoom >= 2):**
```python
DRAW_ORDER = [
    "landuse",
    "water", 
    "building",
    "road",
    "boundary",
    "water_label",
    "place_label",
    "road_label",
]
```

### 5. Style System (`style.py`)

Simplified subset of Mapbox GL styles.

```python
DEFAULT_STYLE = {
    "background": "#1a1a2e",
    
    "layers": {
        "water": {
            "type": "fill",
            "fill_color": "#16213e",
        },
        "landuse": {
            "type": "fill",
            "fill_color": "#1f1f3a",
        },
        "building": {
            "type": "fill",
            "fill_color": "#2d2d44",
            "stroke_color": "#3d3d5c",
        },
        "road": {
            "type": "line",
            "stroke_color": "#4a4a6a",
            "width": {
                "motorway": 2.0,
                "primary": 1.5,
                "secondary": 1.0,
                "tertiary": 0.75,
                "default": 0.5,
            },
        },
        "boundary": {
            "type": "line",
            "stroke_color": "#6a6a8a",
            "width": 1.0,
            "dash": [4, 2],
        },
        "water_label": {
            "type": "symbol",
            "text_color": "#4a6a8a",
        },
        "place_label": {
            "type": "symbol",
            "text_color": "#e0e0e0",
        },
        "road_label": {
            "type": "symbol",
            "text_color": "#8a8a9a",
        },
    },
    
    # Width multiplier per zoom level
    "zoom_factors": {
        10: 0.5,
        12: 0.75,
        14: 1.0,
        16: 1.5,
        18: 2.0,
    },
}
```

**Supported style properties:**
- `fill_color` - Polygon fill (hex color)
- `stroke_color` - Line/outline color
- `width` - Line width (number or dict by feature class)
- `text_color` - Label color
- `dash` - Dashed line pattern [on, off]

### 6. LabelBuffer (`labels.py`)

Manages label placement with collision detection.

```python
class LabelBuffer:
    def __init__(self, width: int, height: int):
        # Grid tracking occupied cells
        self.occupied = [[False] * width for _ in range(height)]
    
    def can_place(self, text: str, x: int, y: int, margin: int = 1) -> bool:
        """Check if label fits without overlapping existing labels."""
        ...
    
    def place(self, text: str, x: int, y: int, margin: int = 1) -> bool:
        """Attempt to place label, return True if successful."""
        ...
    
    def clear(self):
        """Reset for new frame."""
        ...
```

### 7. MapWidget (`widget.py`)

Textual widget using Line API for efficient rendering.

```python
from textual.widget import Widget
from textual.strip import Strip
from textual.reactive import reactive

class MapWidget(Widget):
    BINDINGS = [
        ("up,k", "pan(0, -1)", "Pan up"),
        ("down,j", "pan(0, 1)", "Pan down"),
        ("left,h", "pan(-1, 0)", "Pan left"),
        ("right,l", "pan(1, 0)", "Pan right"),
        ("+,=", "zoom(1)", "Zoom in"),
        ("-", "zoom(-1)", "Zoom out"),
    ]
    
    center = reactive((0.0, 0.0))  # (lat, lon)
    zoom = reactive(10)
    
    def __init__(
        self,
        center: tuple[float, float] = (0.0, 0.0),
        zoom: int = 10,
        **kwargs
    ):
        super().__init__(**kwargs)
        self.center = center
        self.zoom = zoom
        self._renderer = Renderer()
    
    def render_line(self, y: int) -> Strip:
        """Return pre-rendered braille line with colors."""
        segments = self._renderer.get_line_segments(y)
        return Strip(segments)
    
    def on_resize(self, event: Resize) -> None:
        """Recalculate viewport on resize."""
        self._renderer.set_size(event.size.width, event.size.height)
        self._request_render()
    
    def watch_center(self, new_center: tuple[float, float]) -> None:
        """React to center changes."""
        self._request_render()
    
    def watch_zoom(self, new_zoom: int) -> None:
        """React to zoom changes."""
        self._request_render()
    
    async def _request_render(self) -> None:
        """Trigger async tile fetch and render."""
        await self._renderer.draw(self.center, self.zoom)
        self.refresh()
    
    # Mouse handling
    def on_mouse_down(self, event: MouseDown) -> None: ...
    def on_mouse_move(self, event: MouseMove) -> None: ...
    def on_mouse_up(self, event: MouseUp) -> None: ...
    def on_mouse_scroll_down(self, event: MouseScrollDown) -> None: ...
    def on_mouse_scroll_up(self, event: MouseScrollUp) -> None: ...
```

### 8. CLI App (`cli.py`)

```python
from textual.app import App
from textual.widgets import Footer, Header

class MapApp(App):
    BINDINGS = [("q", "quit", "Quit")]
    
    def __init__(self, lat: float, lon: float, zoom: int):
        super().__init__()
        self.initial_center = (lat, lon)
        self.initial_zoom = zoom
    
    def compose(self):
        yield Header()
        yield MapWidget(
            center=self.initial_center,
            zoom=self.initial_zoom,
        )
        yield Footer()

def main():
    import argparse
    parser = argparse.ArgumentParser(description="Terminal map viewer")
    parser.add_argument("--lat", type=float, default=0.0)
    parser.add_argument("--lon", type=float, default=0.0)
    parser.add_argument("--zoom", type=int, default=10)
    args = parser.parse_args()
    
    app = MapApp(args.lat, args.lon, args.zoom)
    app.run()
```

## Interactions

| Input | Action |
|-------|--------|
| Arrow keys / hjkl | Pan map |
| Mouse drag | Pan map |
| Mouse wheel | Zoom in/out |
| `+` / `-` | Zoom in/out |
| `q` | Quit (CLI only) |

## Dependencies

```toml
[project]
name = "textual-map"
version = "0.1.0"
requires-python = ">=3.13"
license = "MIT"
dependencies = [
    "textual>=0.50.0",          # TUI framework
    "httpx",                     # Async HTTP client
    "mapbox-vector-tile",        # MVT protobuf parsing
    "diskcache",                 # Tile caching (SQLite-backed)
    "platformdirs",              # Cross-platform cache directory
    "mapbox-earcut",             # Polygon triangulation
]

[project.scripts]
textual-map = "textual_map.cli:main"
```

## Widget API

```python
from textual_map import MapWidget

class MyApp(App):
    def compose(self):
        yield MapWidget(
            center=(41.0082, 28.9784),  # Istanbul
            zoom=12,
            id="map"
        )
    
    def on_mount(self):
        map_widget = self.query_one("#map", MapWidget)
        map_widget.center = (48.8566, 2.3522)  # Paris
        map_widget.zoom = 14
```

## Rendering Pipeline

```
1. User interaction (pan/zoom/resize)
         ↓
2. Calculate visible tile range
   - viewport size (chars × 2, chars × 4 for braille resolution)
   - center lat/lon → tile x,y at zoom
   - determine tile grid (typically 3×3 around center)
         ↓
3. Fetch tiles (parallel async)
   - Check diskcache first
   - Fetch missing from OpenFreeMap
   - Store in cache with zoom tag
         ↓
4. Parse MVT tiles
   - mapbox-vector-tile extracts layers
   - Each layer has features with geometry + properties
         ↓
5. Render features to Canvas
   - For each layer in draw order:
     - Apply style (color, width)
     - Draw geometry (polygon/line/point)
   - Labels rendered last with collision detection
         ↓
6. Output via Line API
   - render_line(y) returns Strip of Rich Segments
   - Textual handles display
```

## Design Decisions

Summary of key decisions made during planning:

| Topic | Decision | Rationale |
|-------|----------|-----------|
| **Data source** | OpenFreeMap | Free, no API key, OSM data |
| **Tile format** | Vector tiles (MVT) | More control than raster |
| **Rendering** | Braille characters | 2x4 resolution per cell |
| **Canvas** | Custom (mapscii-inspired) | drawille is AGPL, no colors |
| **Spatial indexing** | Tile-level culling only | Simpler for v1, add rtree later if needed |
| **Style system** | Simple Python dict | Subset of Mapbox GL, not full spec |
| **Labels** | Yes, with collision detection | Essential for usability |
| **Caching** | `diskcache` (SQLite-backed) | LRU eviction, tags for zoom levels |
| **License** | MIT | Permissive, library-friendly |

## Future Enhancements (v2+)

- Configurable color schemes / themes
- Multiple rendering modes (ASCII blocks, half-blocks)
- Markers/pins API
- Search/geocoding integration
- Offline MBTiles support
- Custom tile sources
- GeoJSON overlay support
- Configurable keybindings
- Spatial indexing with `rtree` or `pyqtree` for dense tiles
