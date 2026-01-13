"""Style: JSON-based map layer styling (MapLibre-compatible naming)."""

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class LayerStyle:
    """Style configuration for a map layer."""

    id: str
    source_layer: str  # from "source-layer" in JSON
    type: str  # "fill", "line", or "symbol"
    color: int = 7
    width: float = 1.0
    minzoom: float = 0
    maxzoom: float = 22
    filter: dict[str, Any] = field(default_factory=dict)


@dataclass
class MapStyle:
    """Complete map style configuration."""

    version: int = 1
    name: str = "default"
    background: int = 0
    layers: list[LayerStyle] = field(default_factory=list)


def load_style(path: Path | str | None = None) -> MapStyle:
    """Load style from JSON file.

    Args:
        path: Path to JSON style file. If None, uses default style.

    Returns:
        MapStyle configuration
    """
    if path is None:
        path = Path(__file__).parent / "styles" / "default.json"
    else:
        path = Path(path)

    with open(path) as f:
        data = json.load(f)

    layers = []
    for layer_data in data.get("layers", []):
        layers.append(
            LayerStyle(
                id=layer_data["id"],
                source_layer=layer_data["source-layer"],  # MapLibre naming
                type=layer_data["type"],
                color=layer_data.get("color", 7),
                width=layer_data.get("width", 1.0),
                minzoom=layer_data.get("minzoom", 0),
                maxzoom=layer_data.get("maxzoom", 22),
                filter=layer_data.get("filter", {}),
            )
        )

    return MapStyle(
        version=data.get("version", 1),
        name=data.get("name", "default"),
        background=data.get("background", 0),
        layers=layers,
    )


def match_filter(feature: dict[str, Any], filter_rules: dict[str, Any]) -> bool:
    """Check if a feature matches filter rules.

    Simple filter format: {"key": value} or {"key": [val1, val2]}

    Args:
        feature: GeoJSON feature with properties
        filter_rules: Dict of property name -> required value(s)

    Returns:
        True if feature matches all filter rules
    """
    if not filter_rules:
        return True

    props = feature.get("properties", {})

    for key, expected in filter_rules.items():
        actual = props.get(key)

        if isinstance(expected, list):
            # Any of the values matches
            if actual not in expected:
                return False
        else:
            # Exact match
            if actual != expected:
                return False

    return True
