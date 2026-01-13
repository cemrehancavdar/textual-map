# textual-map

A terminal map widget and library for Textual, inspired by mapscii.

## Features

- Interactive map widget for Textual applications
- Braille-based rendering for high resolution
- OpenFreeMap vector tiles (no API key required)
- Keyboard and mouse navigation
- Standalone CLI application

## Installation

```bash
pip install textual-map
```

## Usage

### As a Widget

```python
from textual.app import App
from textual_map import MapWidget

class MyApp(App):
    def compose(self):
        yield MapWidget(
            center=(41.0082, 28.9784),  # Istanbul
            zoom=12,
        )

if __name__ == "__main__":
    MyApp().run()
```

### As a CLI

```bash
textual-map --lat 41.0082 --lon 28.9784 --zoom 12
```

## License

MIT
