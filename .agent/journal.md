# textual-map Technical Journal

---
### [OK] SMOOTH-ZOOM | 2026-01-13
- **Status**: [OK] ADOPTED
- **Objective**: Make zooming feel smooth without black flicker
- **Hypothesis**: Double-buffering prevents showing cleared canvas
- **Approach**: 
    1. Reduced debounce from 80ms to 30ms
    2. Use run_worker() for async render (fixes hang)
    3. Double-buffer: render to new canvas, swap when complete
- **Result**: 
    - No black screen between renders
    - Old frame shows until new frame is ready
    - 30ms debounce = responsive feel
- **The Delta**: 
    - Single buffer: clear → fetch → render (shows black during fetch)
    - Double buffer: fetch → render → swap (no black ever)
- **Next Step**: Consider zoom-to-cursor for natural feel
---

### [OK] RENDER-PERF-LRU | 2026-01-13
- **Status**: [OK] ADOPTED
- **Objective**: Speed up map rendering
- **Hypothesis**: MVT decode is bottleneck; caching decoded tiles will help
- **Approach**: 
    1. Profiled render pipeline: fetch=1ms, decode=230ms, canvas=35ms
    2. Added LRU cache (128 tiles) for decoded MVT data
    3. Added ThreadPoolExecutor for parallel decode (limited by GIL)
    4. Tested vt2geojson decoder (slower, not adopted)
    5. Tested multiprocessing (pickle issues, not adopted)
- **Result**: 
    - Cold cache (decode): 250ms (unchanged, GIL blocks parallelism)
    - Warm cache (LRU hit): 45ms (5x faster!)
    - Interactive panning/zoom: 22fps (was 3fps)
- **The Delta**: 
    - LRU cache gives 5x speedup for re-renders
    - ThreadPool provides code structure for future native decoder
    - True parallel decode blocked by Python GIL
- **Next Step**: Consider native Rust/C MVT decoder for cold cache speedup
---

### [OK] OCEAN-FILL-FIX | 2026-01-13
- **Status**: [OK] ADOPTED
- **Objective**: Fix ocean not rendering as filled blue, fix render timeout
- **Hypothesis**: Earcut ring indices were wrong; park layer had massive polygons
- **Approach**: 
    1. Fixed earcut ring_indices format (remove leading 0)
    2. Optimized _fill_triangle with scanline clipping
    3. Removed park layer (Alaska parks: 22k+ points caused timeout)
    4. Added zoom debouncing (0.08s) for smoother UX
    5. Unified water colors (fill + labels = same blue)
- **Result**: 
    - Ocean renders as solid blue braille (⣿)
    - Render time: 0.07s (was timeout/infinite)
    - Zoom increment: 0.25 (smoother stepping)
    - All water uses color 69 (bright blue)
- **The Delta**: 
    - Earcut fix: `[0, n]` → `[n]` for ring indices
    - Performance: scanline O(height*3) vs bresenham O(edge_pixels)
    - Park removal: 22k point polygons were killing performance
- **Next Step**: Consider polygon simplification for large features
---

### [OK] MAPSCII-STYLE | 2026-01-13
- **Status**: [OK] ADOPTED
- **Objective**: Use exact mapscii styling for colors
- **Hypothesis**: Mapscii's dark.json provides optimal terminal map colors
- **Approach**: 
    1. Fetched mapscii/styles/dark.json from GitHub
    2. Converted hex colors to xterm-256
    3. Applied same layer order and colors
- **Result**: 
    - Water: #5f87ff = 69 (bright blue)
    - Roads: #fc8 = 221 (orange), #fea = 229 (yellow)
    - Cities: #f00 = 196 (red)
    - Boundaries: #fff = 231 (white)
    - Background: #000 = 16 (black)
    - Maritime boundaries filtered out
- **The Delta**: From custom colors to exact mapscii palette
- **Next Step**: Fine-tune zoom-dependent styling
---

### [OK] GRANULAR-ZOOM | 2026-01-13
- **Status**: [OK] ADOPTED
- **Objective**: Make zoom more granular (was too fast with integer steps)
- **Hypothesis**: Fractional zoom (0.5 increments) provides smoother experience
- **Approach**: 
    1. Changed zoom from `int` to `float` throughout
    2. ZOOM_INCREMENT = 0.5 (configurable)
    3. Viewport.tile_zoom for tile fetching, zoom_scale for rendering
- **Result**: 
    - Smooth zoom transitions (0.5 step per scroll/keypress)
    - Tiles scale proportionally with fractional zoom
    - All 17 tests pass
- **The Delta**: From jarring 2x jumps to smooth 1.4x scaling per step
- **Next Step**: Consider variable increment based on zoom level
---

### [OK] Y-FLIP-AND-BRAILLE-ONLY | 2026-01-13
- **Status**: [OK] ADOPTED
- **Objective**: Fix upside-down map, use braille-only rendering
- **Hypothesis**: MVT Y-axis needs flipping; all features via braille dots
- **Approach**: 
    1. Flip Y in `_tile_to_screen`: `screen_y = extent - tile_y`
    2. Background = black (empty), all features as colored braille
- **Result**: 
    - Map correctly oriented (north up)
    - Black background, braille dots for all features
    - Boundaries: gray (247), Labels: white (255), Water: cyan (39)
    - Lakes/rivers visible as cyan braille, ocean = empty (black)
- **The Delta**: 
    - Fixed: MVT uses Y=0 at bottom, screen uses Y=0 at top
    - Braille-only: no background color fills, only dot patterns
- **Next Step**: Consider adding coastline layer for land/water boundary
---

### [OK] SNAPSHOT-TESTING | 2026-01-13
- **Status**: [OK] ADOPTED
- **Objective**: Add visual snapshot testing for the app
- **Hypothesis**: pytest-textual-snapshot provides reliable visual regression testing
- **Approach**: Install pytest-textual-snapshot, create comprehensive test suite
- **Result**: 
    - 9 snapshot tests created and passing
    - Tests cover: initial load, different locations, zoom levels, interactions
    - SVG snapshots generated in tests/__snapshots__/
    - Widget size issue fixed (was height=1, now fills space)
- **The Delta**: From manual testing to automated visual regression tests
- **Next Step**: Add more edge case tests, consider mocking tile source for faster/deterministic tests
---

### [OK] V1-IMPLEMENTATION | 2026-01-13
- **Status**: [OK] ADOPTED
- **Objective**: Implement full textual-map v1
- **Hypothesis**: mapscii-inspired architecture renders maps in terminal
- **Approach**: Implement all modules: braille, canvas, tile, renderer, widget, cli
- **Result**: 
    - All 10 modules implemented
    - Tile fetching works (OpenFreeMap dynamic URL resolved)
    - Braille rendering produces visible map output
    - CLI and widget ready for use
- **The Delta**: From spec to working implementation
- **Next Step**: User testing, bug fixes, performance tuning
---

### [OK] SPEC-COMPLETE | 2026-01-13
- **Status**: [OK] ADOPTED
- **Objective**: Define architecture for textual-map library
- **Hypothesis**: mapscii-inspired architecture will work well for Textual
- **Approach**: Research mapscii, drawille, Textual widgets; iterative spec refinement
- **Result**: 
    - Spec: Complete with all components defined
    - Canvas: Custom implementation (drawille unsuitable - AGPL, no colors)
    - Caching: diskcache selected
    - License: MIT
- **The Delta**: First complete specification
- **Next Step**: Begin implementation starting with BrailleBuffer/Canvas
---

## Key Decisions Log

| Date | Decision | Rationale |
|------|----------|-----------|
| 2026-01-13 | pytest-textual-snapshot for testing | Official Textual testing tool, SVG snapshots |
| 2026-01-13 | OpenFreeMap as data source | Free, no API key, stable/{z}/{x}/{y} |
| 2026-01-13 | Vector tiles (MVT) over raster | More control, smaller size |
| 2026-01-13 | Custom canvas over drawille | AGPL license, no color support |
| 2026-01-13 | diskcache for tile caching | SQLite-backed, LRU, tags |
| 2026-01-13 | Tile-level culling only | Simpler for v1, rtree later |
| 2026-01-13 | MIT license | Permissive, library-friendly |
