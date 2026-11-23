"""Report basic statistics for the captured screenshots (sanity check, no vision)."""
import sys
from pathlib import Path

from PIL import Image

for path in sorted(Path("tools/shots").glob("*.png")):
    with Image.open(path) as image:
        rgb = image.convert("RGB")
        colors = rgb.getcolors(maxcolors=1 << 24) or []
        colors.sort(reverse=True)
        width, height = rgb.size
        # fraction of pixels taken by the most common colour (blank image ~1.0)
        top = colors[0][0] / (width * height)
        extrema = rgb.getextrema()
        print(f"{path.name}: {width}x{height} bytes={path.stat().st_size} "
              f"unique_colors={len(colors)} top_color_share={top:.3f} extrema={extrema}")