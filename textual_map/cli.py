"""CLI: Standalone terminal map viewer application."""

import argparse
from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import Footer, Header

from textual_map.widget import MapWidget


class MapApp(App):
    """Standalone map viewer application."""

    TITLE = "textual-map"

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("r", "reset", "Reset view"),
        Binding("c", "show_coords", "Show coords"),
    ]

    CSS = """
    MapWidget {
        width: 100%;
        height: 1fr;
    }
    """

    def __init__(
        self,
        lat: float = 0.0,
        lon: float = 0.0,
        zoom: int = 10,
        style_path: Path | str | None = None,
    ):
        """
        Initialize app.

        Args:
            lat: Initial latitude
            lon: Initial longitude
            zoom: Initial zoom level
            style_path: Path to custom JSON style file
        """
        super().__init__()
        self.initial_lat = lat
        self.initial_lon = lon
        self.initial_zoom = zoom
        self.style_path = style_path

    def compose(self) -> ComposeResult:
        """Compose the UI."""
        yield Header()
        yield MapWidget(
            center=(self.initial_lat, self.initial_lon),
            zoom=self.initial_zoom,
            style_path=self.style_path,
            id="map",
        )
        yield Footer()

    def action_reset(self) -> None:
        """Reset to initial view."""
        map_widget = self.query_one("#map", MapWidget)
        map_widget.center = (self.initial_lat, self.initial_lon)
        map_widget.zoom = self.initial_zoom

    def action_show_coords(self) -> None:
        """Show current coordinates in title."""
        map_widget = self.query_one("#map", MapWidget)
        lat, lon = map_widget.center
        self.title = f"textual-map | {lat:.4f}, {lon:.4f} | z{map_widget.zoom}"


def main() -> None:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Terminal map viewer",
        prog="textual-map",
    )
    parser.add_argument(
        "--lat",
        type=float,
        default=0.0,
        help="Initial latitude (default: 0.0)",
    )
    parser.add_argument(
        "--lon",
        type=float,
        default=0.0,
        help="Initial longitude (default: 0.0)",
    )
    parser.add_argument(
        "--zoom",
        "-z",
        type=int,
        default=10,
        help="Initial zoom level 0-18 (default: 10)",
    )
    parser.add_argument(
        "--style",
        "-s",
        type=Path,
        default=None,
        help="Path to custom JSON style file",
    )

    args = parser.parse_args()

    app = MapApp(
        lat=args.lat,
        lon=args.lon,
        zoom=args.zoom,
        style_path=args.style,
    )
    app.run()


if __name__ == "__main__":
    main()
