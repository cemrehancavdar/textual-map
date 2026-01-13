"""BrailleBuffer: Dense pixel buffer with color support for braille rendering."""

from rich.segment import Segment
from rich.style import Style


class BrailleBuffer:
    """
    Dense braille buffer with color support.

    Each terminal cell displays a 2x4 braille pattern (8 pixels per cell).
    The buffer stores pixel data and colors, then converts to Rich Segments.

    Braille bit positions:
        [0] [3]    ⠁ ⠈
        [1] [4]    ⠂ ⠐
        [2] [5]    ⠄ ⠠
        [6] [7]    ⡀ ⢀

    Unicode braille: 0x2800 + byte_value
    """

    # Maps (y % 4, x % 2) to bit mask
    PIXEL_MAP = (
        (0x01, 0x08),  # row 0
        (0x02, 0x10),  # row 1
        (0x04, 0x20),  # row 2
        (0x40, 0x80),  # row 3
    )

    BRAILLE_OFFSET = 0x2800

    def __init__(self, width: int, height: int):
        """
        Initialize buffer.

        Args:
            width: Width in braille dots (should be 2x terminal chars)
            height: Height in braille dots (should be 4x terminal chars)
        """
        self.width = width
        self.height = height
        self.char_width = width // 2
        self.char_height = height // 4

        size = self.char_width * self.char_height
        self.pixels = bytearray(size)
        self.foreground = [0] * size  # xterm-256 color index
        self.background = [0] * size  # xterm-256 color index
        self.chars: list[str | None] = [None] * size  # text overrides

        self._global_background: int = 0

    def clear(self) -> None:
        """Reset all buffers to empty state."""
        size = len(self.pixels)
        for i in range(size):
            self.pixels[i] = 0
            self.foreground[i] = 0
            self.background[i] = self._global_background
            self.chars[i] = None

    def set_global_background(self, color: int) -> None:
        """Set default background color for all cells."""
        self._global_background = color
        for i in range(len(self.background)):
            if self.background[i] == 0:
                self.background[i] = color

    def set_pixel(self, x: int, y: int, color: int = 7) -> None:
        """
        Set a braille dot with color.

        Args:
            x: X coordinate in braille dots
            y: Y coordinate in braille dots
            color: xterm-256 color index (default: 7 = white)
        """
        if not (0 <= x < self.width and 0 <= y < self.height):
            return

        idx = (x // 2) + (y // 4) * self.char_width
        mask = self.PIXEL_MAP[y % 4][x % 2]
        self.pixels[idx] |= mask
        self.foreground[idx] = color

    def unset_pixel(self, x: int, y: int) -> None:
        """Clear a braille dot."""
        if not (0 <= x < self.width and 0 <= y < self.height):
            return

        idx = (x // 2) + (y // 4) * self.char_width
        mask = self.PIXEL_MAP[y % 4][x % 2]
        self.pixels[idx] &= ~mask

    def set_background(self, x: int, y: int, color: int) -> None:
        """Set background color for a cell."""
        if not (0 <= x < self.width and 0 <= y < self.height):
            return

        idx = (x // 2) + (y // 4) * self.char_width
        self.background[idx] = color

    def set_char(self, char: str, x: int, y: int, color: int) -> None:
        """
        Set a character at position (overrides braille).

        Args:
            char: Single character to display
            x: X coordinate in braille dots
            y: Y coordinate in braille dots
            color: xterm-256 color index
        """
        if not (0 <= x < self.width and 0 <= y < self.height):
            return

        idx = (x // 2) + (y // 4) * self.char_width
        self.chars[idx] = char
        self.foreground[idx] = color

    def get_line_segments(self, char_y: int) -> list[Segment]:
        """
        Get Rich Segments for a single terminal line.

        Args:
            char_y: Line index in terminal characters (0-based)

        Returns:
            List of Rich Segment objects for this line
        """
        if not (0 <= char_y < self.char_height):
            return []

        segments: list[Segment] = []

        for char_x in range(self.char_width):
            idx = char_x + char_y * self.char_width

            # Use text char if set, otherwise braille
            char = self.chars[idx]
            if char is None:
                char = chr(self.BRAILLE_OFFSET + self.pixels[idx])

            # Build style from colors
            fg = self.foreground[idx]
            bg = self.background[idx]

            if fg and bg:
                style = Style(color=f"color({fg})", bgcolor=f"color({bg})")
            elif fg:
                style = Style(color=f"color({fg})")
            elif bg:
                style = Style(bgcolor=f"color({bg})")
            else:
                style = Style()

            segments.append(Segment(char, style))

        return segments

    def get_all_segments(self) -> list[list[Segment]]:
        """Get all lines as segments."""
        return [self.get_line_segments(y) for y in range(self.char_height)]


def hex_to_xterm256(hex_color: str) -> int:
    """
    Convert hex color (#RRGGBB) to closest xterm-256 color code.

    Args:
        hex_color: Color string like "#1a1a2e"

    Returns:
        xterm-256 color index (0-255)
    """
    # Remove # prefix if present
    hex_color = hex_color.lstrip("#")

    r = int(hex_color[0:2], 16)
    g = int(hex_color[2:4], 16)
    b = int(hex_color[4:6], 16)

    # Check grayscale ramp (232-255) for grays
    if r == g == b:
        if r < 8:
            return 16  # black
        if r > 248:
            return 231  # white
        return round((r - 8) / 247 * 24) + 232

    # 6x6x6 color cube (16-231)
    r_idx = round(r / 255 * 5)
    g_idx = round(g / 255 * 5)
    b_idx = round(b / 255 * 5)

    return 16 + 36 * r_idx + 6 * g_idx + b_idx
