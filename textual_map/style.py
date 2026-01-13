"""Style: Map layer styling definitions."""

from dataclasses import dataclass, field


@dataclass
class LayerStyle:
    """Style configuration for a map layer."""

    type: str  # "fill", "line", or "symbol"
    color: int = 7  # xterm-256 color (default white)
    width: float = 1.0
    min_zoom: float = 0
    max_zoom: float = 22


@dataclass
class MapStyle:
    """Complete map style configuration."""

    background: int = 0
    layers: dict[str, LayerStyle] = field(default_factory=dict)

    def get_layer_style(self, layer_name: str) -> LayerStyle | None:
        """Get style for a layer."""
        return self.layers.get(layer_name)


# Standard xterm-256 colors
class Colors:
    """Standard terminal colors (xterm-256)."""

    BLACK = 16
    WHITE = 231
    BLUE = 69  # Water
    GREEN = 71  # Land features
    YELLOW = 229  # Roads
    RED = 196  # Cities
    GRAY = 243  # Boundaries


def create_default_style() -> MapStyle:
    """Create standard map style.

    Layers rendered (back to front):
    - water: Blue filled polygons
    - transportation: Yellow lines (roads)
    - boundary: Gray lines (borders)
    - place: Red labels (cities)
    - water_name: Blue labels (seas, lakes)
    """
    return MapStyle(
        background=Colors.BLACK,
        layers={
            # Water bodies - blue fill
            "water": LayerStyle(
                type="fill",
                color=Colors.BLUE,
            ),
            # Roads - yellow lines, visible from zoom 5
            "transportation": LayerStyle(
                type="line",
                color=Colors.YELLOW,
                width=1.0,
                min_zoom=5,
            ),
            # Country boundaries - gray lines, visible from zoom 3
            "boundary": LayerStyle(
                type="line",
                color=Colors.GRAY,
                width=1.0,
                min_zoom=3,
            ),
            # City labels - red text
            "place": LayerStyle(
                type="symbol",
                color=Colors.RED,
            ),
            # Water labels - blue text
            "water_name": LayerStyle(
                type="symbol",
                color=Colors.BLUE,
            ),
        },
    )


# Layers to render (back to front order)
DRAW_ORDER = [
    "water",
    "transportation",
    "boundary",
]

# Label layers (rendered last)
LABEL_LAYERS = [
    "water_name",
    "place",
]
