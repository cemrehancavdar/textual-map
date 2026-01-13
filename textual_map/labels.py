"""LabelBuffer: Label placement with collision detection."""

from dataclasses import dataclass


@dataclass
class PlacedLabel:
    """A label that has been placed."""

    text: str
    x: int
    y: int
    width: int
    height: int
    priority: int = 0


class LabelBuffer:
    """
    Manages label placement with collision detection.

    Tracks occupied screen regions to prevent label overlap.
    """

    def __init__(self, width: int, height: int):
        """
        Initialize label buffer.

        Args:
            width: Width in terminal characters
            height: Height in terminal characters
        """
        self.width = width
        self.height = height

        # Grid tracking occupied cells
        self.occupied: list[list[bool]] = [[False] * width for _ in range(height)]

        # Placed labels for reference
        self.labels: list[PlacedLabel] = []

    def clear(self) -> None:
        """Reset for new frame."""
        for row in self.occupied:
            for i in range(len(row)):
                row[i] = False
        self.labels.clear()

    def can_place(
        self,
        text: str,
        x: int,
        y: int,
        margin: int = 1,
    ) -> bool:
        """
        Check if label fits without overlapping existing labels.

        Args:
            text: Label text
            x: X coordinate in terminal chars
            y: Y coordinate in terminal chars
            margin: Margin around label (default 1)

        Returns:
            True if label can be placed
        """
        text_width = len(text)

        # Check bounds
        if x < 0 or y < 0:
            return False
        if x + text_width > self.width:
            return False
        if y >= self.height:
            return False

        # Check collision with margin
        y_start = max(0, y - margin)
        y_end = min(self.height, y + 1 + margin)
        x_start = max(0, x - margin)
        x_end = min(self.width, x + text_width + margin)

        for cy in range(y_start, y_end):
            for cx in range(x_start, x_end):
                if self.occupied[cy][cx]:
                    return False

        return True

    def place(
        self,
        text: str,
        x: int,
        y: int,
        margin: int = 1,
        priority: int = 0,
    ) -> bool:
        """
        Attempt to place label.

        Args:
            text: Label text
            x: X coordinate in terminal chars
            y: Y coordinate in terminal chars
            margin: Margin around label
            priority: Label priority (higher = more important)

        Returns:
            True if label was placed successfully
        """
        if not self.can_place(text, x, y, margin):
            return False

        text_width = len(text)

        # Mark cells as occupied
        y_start = max(0, y - margin)
        y_end = min(self.height, y + 1 + margin)
        x_start = max(0, x - margin)
        x_end = min(self.width, x + text_width + margin)

        for cy in range(y_start, y_end):
            for cx in range(x_start, x_end):
                self.occupied[cy][cx] = True

        # Record placed label
        self.labels.append(
            PlacedLabel(
                text=text,
                x=x,
                y=y,
                width=text_width,
                height=1,
                priority=priority,
            )
        )

        return True

    def try_place_with_offset(
        self,
        text: str,
        x: int,
        y: int,
        margin: int = 1,
        offsets: list[tuple[int, int]] | None = None,
    ) -> tuple[int, int] | None:
        """
        Try to place label at position or nearby offsets.

        Args:
            text: Label text
            x: Preferred X coordinate
            y: Preferred Y coordinate
            margin: Margin around label
            offsets: List of (dx, dy) offsets to try

        Returns:
            (x, y) where label was placed, or None if failed
        """
        if offsets is None:
            offsets = [
                (0, 0),  # Center
                (-len(text), 0),  # Left
                (1, 0),  # Right
                (0, -1),  # Above
                (0, 1),  # Below
            ]

        for dx, dy in offsets:
            nx, ny = x + dx, y + dy
            if self.place(text, nx, ny, margin):
                return (nx, ny)

        return None
