"""Canvas: Drawing primitives using BrailleBuffer."""

from typing import Iterator

import numpy as np
from mapbox_earcut import triangulate_float32
from rich.segment import Segment

from textual_map.braille import BrailleBuffer


class Canvas:
    """
    Drawing primitives on top of BrailleBuffer.

    Provides line, polyline, polygon, and text drawing methods.
    Uses Bresenham's algorithm for lines and earcut for polygon triangulation.
    """

    def __init__(self, char_width: int, char_height: int):
        """
        Initialize canvas.

        Args:
            char_width: Width in terminal characters
            char_height: Height in terminal characters
        """
        self.char_width = char_width
        self.char_height = char_height
        self.width = char_width * 2  # braille dot width
        self.height = char_height * 4  # braille dot height
        self.buffer = BrailleBuffer(self.width, self.height)

    def clear(self) -> None:
        """Clear the canvas."""
        self.buffer.clear()

    def set_background(self, color: int) -> None:
        """Set global background color."""
        self.buffer.set_global_background(color)

    def pixel(self, x: int, y: int, color: int) -> None:
        """Set a single pixel."""
        self.buffer.set_pixel(x, y, color)

    def line(
        self,
        x0: int,
        y0: int,
        x1: int,
        y1: int,
        color: int,
        width: int = 1,
    ) -> None:
        """
        Draw a line using Bresenham's algorithm with viewport clipping.

        Args:
            x0, y0: Start point
            x1, y1: End point
            color: xterm-256 color index
            width: Line width in pixels (default 1)
        """
        # Clip line to viewport using Cohen-Sutherland algorithm
        clipped = self._clip_line(x0, y0, x1, y1)
        if clipped is None:
            return  # Line entirely outside viewport

        x0, y0, x1, y1 = clipped

        for x, y in self._bresenham(x0, y0, x1, y1):
            if width <= 1:
                self.buffer.set_pixel(x, y, color)
            else:
                # Draw thick line by setting pixels in perpendicular direction
                half_width = width // 2
                for dy in range(-half_width, half_width + 1):
                    for dx in range(-half_width, half_width + 1):
                        if dx * dx + dy * dy <= half_width * half_width:
                            self.buffer.set_pixel(x + dx, y + dy, color)

    def polyline(
        self,
        points: list[tuple[int, int]],
        color: int,
        width: int = 1,
    ) -> None:
        """
        Draw connected line segments.

        Args:
            points: List of (x, y) coordinates
            color: xterm-256 color index
            width: Line width in pixels
        """
        if len(points) < 2:
            return

        for i in range(1, len(points)):
            x0, y0 = points[i - 1]
            x1, y1 = points[i]
            self.line(x0, y0, x1, y1, color, width)

    def polygon(
        self,
        rings: list[list[tuple[int, int]]],
        color: int,
    ) -> None:
        """
        Draw a filled polygon using earcut triangulation.

        Args:
            rings: List of rings. First ring is outer boundary,
                   subsequent rings are holes.
            color: xterm-256 color index
        """
        if not rings or len(rings[0]) < 3:
            return

        # Flatten rings to vertices array
        # mapbox_earcut expects ring_end_indices as cumulative end positions
        # For rings with [4, 3] points: indices should be [4, 7]
        vertices: list[float] = []
        ring_indices: list[int] = []

        for ring in rings:
            for x, y in ring:
                vertices.extend([float(x), float(y)])
            ring_indices.append(len(vertices) // 2)

        if len(vertices) < 6:  # Need at least 3 points
            return

        try:
            # Triangulate using mapbox-earcut
            verts = np.array(vertices, dtype=np.float32).reshape(-1, 2)
            rings_arr = np.array(ring_indices, dtype=np.uint32)
            triangles = triangulate_float32(verts, rings_arr)

            # Fill each triangle
            for i in range(0, len(triangles), 3):
                p0 = (int(verts[triangles[i]][0]), int(verts[triangles[i]][1]))
                p1 = (int(verts[triangles[i + 1]][0]), int(verts[triangles[i + 1]][1]))
                p2 = (int(verts[triangles[i + 2]][0]), int(verts[triangles[i + 2]][1]))
                self._fill_triangle(p0, p1, p2, color)
        except Exception:
            # Fallback: just draw the outline
            for ring in rings:
                if len(ring) >= 2:
                    self.polyline(ring + [ring[0]], color, width=1)

    def text(self, text: str, x: int, y: int, color: int) -> None:
        """
        Draw text label.

        Each character takes 2 braille dot columns.

        Args:
            text: Text string to draw
            x: X coordinate in braille dots
            y: Y coordinate in braille dots
            color: xterm-256 color index
        """
        for i, char in enumerate(text):
            self.buffer.set_char(char, x + i * 2, y, color)

    def get_line_segments(self, char_y: int) -> list[Segment]:
        """Get Rich Segments for a terminal line."""
        return self.buffer.get_line_segments(char_y)

    def _clip_line(
        self,
        x0: int,
        y0: int,
        x1: int,
        y1: int,
    ) -> tuple[int, int, int, int] | None:
        """
        Clip line to viewport using Cohen-Sutherland algorithm.

        Returns:
            Clipped (x0, y0, x1, y1) or None if line is entirely outside.
        """
        # Region codes
        INSIDE = 0
        LEFT = 1
        RIGHT = 2
        BOTTOM = 4
        TOP = 8

        x_min, y_min = 0, 0
        x_max, y_max = self.width - 1, self.height - 1

        def compute_code(x: int, y: int) -> int:
            code = INSIDE
            if x < x_min:
                code |= LEFT
            elif x > x_max:
                code |= RIGHT
            if y < y_min:
                code |= TOP
            elif y > y_max:
                code |= BOTTOM
            return code

        code0 = compute_code(x0, y0)
        code1 = compute_code(x1, y1)

        while True:
            if (code0 | code1) == 0:
                # Both inside
                return (x0, y0, x1, y1)
            elif (code0 & code1) != 0:
                # Both outside same region
                return None
            else:
                # Line needs clipping
                code_out = code0 if code0 != 0 else code1

                # Find intersection
                if code_out & BOTTOM:
                    x = x0 + (x1 - x0) * (y_max - y0) // (y1 - y0) if y1 != y0 else x0
                    y = y_max
                elif code_out & TOP:
                    x = x0 + (x1 - x0) * (y_min - y0) // (y1 - y0) if y1 != y0 else x0
                    y = y_min
                elif code_out & RIGHT:
                    y = y0 + (y1 - y0) * (x_max - x0) // (x1 - x0) if x1 != x0 else y0
                    x = x_max
                elif code_out & LEFT:
                    y = y0 + (y1 - y0) * (x_min - x0) // (x1 - x0) if x1 != x0 else y0
                    x = x_min
                else:
                    return None

                if code_out == code0:
                    x0, y0 = x, y
                    code0 = compute_code(x0, y0)
                else:
                    x1, y1 = x, y
                    code1 = compute_code(x1, y1)

    def _bresenham(
        self,
        x0: int,
        y0: int,
        x1: int,
        y1: int,
    ) -> Iterator[tuple[int, int]]:
        """
        Generate points along a line using Bresenham's algorithm.

        Yields:
            (x, y) coordinates along the line
        """
        dx = abs(x1 - x0)
        dy = abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx - dy

        x, y = x0, y0

        while True:
            yield x, y

            if x == x1 and y == y1:
                break

            e2 = 2 * err

            if e2 > -dy:
                err -= dy
                x += sx

            if e2 < dx:
                err += dx
                y += sy

    def _fill_triangle(
        self,
        p0: tuple[int, int],
        p1: tuple[int, int],
        p2: tuple[int, int],
        color: int,
    ) -> None:
        """
        Fill a triangle using scanline algorithm with viewport clipping.

        Args:
            p0, p1, p2: Triangle vertices
            color: xterm-256 color index
        """
        # Get bounding box clipped to viewport
        min_y = max(0, min(p0[1], p1[1], p2[1]))
        max_y = min(self.height - 1, max(p0[1], p1[1], p2[1]))

        # Skip if entirely outside viewport vertically
        if min_y > max_y:
            return

        # For each scanline, compute x intersections with triangle edges
        # This is much faster than generating all edge points
        edges = [(p0, p1), (p1, p2), (p2, p0)]

        for y in range(min_y, max_y + 1):
            x_intersections: list[int] = []

            for (x0, y0), (x1, y1) in edges:
                # Check if this edge crosses scanline y
                if (y0 <= y < y1) or (y1 <= y < y0):
                    # Calculate x intersection using linear interpolation
                    if y1 != y0:
                        t = (y - y0) / (y1 - y0)
                        x = int(x0 + t * (x1 - x0))
                        x_intersections.append(x)
                elif y0 == y1 == y:
                    # Horizontal edge on scanline
                    x_intersections.extend([x0, x1])

            if len(x_intersections) >= 2:
                fill_min_x = max(0, min(x_intersections))
                fill_max_x = min(self.width - 1, max(x_intersections))
                for x in range(fill_min_x, fill_max_x + 1):
                    self.buffer.set_pixel(x, y, color)
