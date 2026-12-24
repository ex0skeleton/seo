from __future__ import annotations

import sys
from collections import deque
from pathlib import Path
from PIL import Image


def classify_and_recolor(img: Image.Image, *, dark_mode: bool) -> Image.Image:
    """Remove white background cleanly and recolor dark pixels to white in dark_mode.

    Blends orange<->black transition pixels smoothly to avoid dark 1px seams.
    """
    rgba = img.convert("RGBA")
    px = rgba.load()
    w, h = rgba.size

    white_thresh = 238
    soft_white_low = 175

    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            min_c = min(r, g, b)
            max_c = max(r, g, b)
            sat = max_c - min_c

            # Pure white background
            if sat < 30 and min_c >= white_thresh:
                px[x, y] = (0, 0, 0, 0)
                continue

            # Soft white anti-alias edge
            if sat < 30 and min_c > soft_white_low:
                t = (white_thresh - min_c) / float(white_thresh - soft_white_low)
                new_a = max(0, min(255, int(a * t)))
                if dark_mode:
                    px[x, y] = (244, 244, 246, new_a)
                else:
                    px[x, y] = (18, 18, 22, new_a)
                continue

            # Warm orange vs dark/transition pixel
            if r > b + 20 and r > g + 5:
                # Orange against white bleed (high blue) vs orange against black seam (low max_c)
                if b > 45 and sat < 200:
                    t = max(0.0, min(1.0, (255 - b) / 210.0))
                    new_a = max(0, min(255, int(255 * t)))
                    out_r = 255
                    out_g = max(0, min(255, int((g - 255 * (1 - t)) / max(t, 0.25))))
                    out_b = max(0, min(30, int((b - 255 * (1 - t)) / max(t, 0.25))))
                    px[x, y] = (out_r, out_g, out_b, new_a)
                elif dark_mode and max_c < 220:
                    # Smooth orange-to-white blend across former orange-to-black seam
                    w_mix = max(0.0, min(1.0, (220 - max_c) / 140.0))
                    out_r = int(255 * (1 - w_mix) + 244 * w_mix)
                    out_g = int(106 * (1 - w_mix) + 244 * w_mix)
                    out_b = int(0 * (1 - w_mix) + 246 * w_mix)
                    px[x, y] = (out_r, out_g, out_b, a)
                else:
                    px[x, y] = (r, g, b, a)
            elif dark_mode:
                # Neutral dark (black arc / 'SEO' text / dark seam) -> crisp white
                lum = (r + g + b) / 3.0
                if lum <= 145:
                    px[x, y] = (244, 244, 246, a)
                else:
                    t = max(0.0, min(1.0, (white_thresh - lum) / float(white_thresh - 145)))
                    px[x, y] = (244, 244, 246, int(a * t))

    return rgba


def keep_largest_mark_components(img: Image.Image) -> Image.Image:
    """Keep only connected components belonging to the magnifying glass + growth bars.

    Excludes the 'S', 'E', 'O' letters and orange bar over 'E' cleanly using exact
    centroid/bounding-box geometry of each connected component.
    """
    rgba = img.convert("RGBA")
    px = rgba.load()
    w, h = rgba.size
    visited = bytearray(w * h)
    components: list[tuple[list[tuple[int, int]], int, int, int, int]] = []

    for sy in range(h):
        for sx in range(w):
            idx = sy * w + sx
            if visited[idx] or px[sx, sy][3] < 24:
                continue
            q = deque([(sx, sy)])
            visited[idx] = 1
            pixels: list[tuple[int, int]] = []
            minx = maxx = sx
            miny = maxy = sy
            while q:
                x, y = q.popleft()
                pixels.append((x, y))
                if x < minx:
                    minx = x
                if x > maxx:
                    maxx = x
                if y < miny:
                    miny = y
                if y > maxy:
                    maxy = y
                for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
                    if 0 <= nx < w and 0 <= ny < h:
                        nidx = ny * w + nx
                        if not visited[nidx] and px[nx, ny][3] >= 24:
                            visited[nidx] = 1
                            q.append((nx, ny))
            if len(pixels) >= 200:
                components.append((pixels, minx, miny, maxx, maxy))

    # The entire magnifying glass icon components start above 45% of image height
    # ('S', 'E', 'O', and the orange bar over 'E' all sit strictly below 50% height!)
    keep_pixels: set[tuple[int, int]] = set()
    for pixels, _minx, miny, _maxx, _maxy in components:
        if miny < int(h * 0.50):
            keep_pixels.update(pixels)

    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    opx = out.load()
    for x, y in keep_pixels:
        opx[x, y] = px[x, y]
    return out


def crop_to_square(img: Image.Image, size: int = 512, pad_ratio: float = 0.08) -> Image.Image:
    bbox = img.getbbox()
    if not bbox:
        return img.resize((size, size), Image.Resampling.LANCZOS)
    cropped = img.crop(bbox)
    cw, ch = cropped.size
    side = int(max(cw, ch) * (1.0 + pad_ratio * 2))
    canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    canvas.paste(cropped, ((side - cw) // 2, (side - ch) // 2), cropped)
    return canvas.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    if len(sys.argv) < 3:
        print("Usage: process_logo.py <input_image> <output_dir>")
        sys.exit(1)

    src = Path(sys.argv[1])
    out_dir = Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)

    raw = Image.open(src)

    dark_alpha = classify_and_recolor(raw, dark_mode=True)
    light_alpha = classify_and_recolor(raw, dark_mode=False)

    crop_to_square(dark_alpha, size=512, pad_ratio=0.06).save(out_dir / "seowiz-logo-dark.png", "PNG")
    crop_to_square(light_alpha, size=512, pad_ratio=0.06).save(out_dir / "seowiz-logo-light.png", "PNG")

    dark_mark = crop_to_square(keep_largest_mark_components(dark_alpha), size=512, pad_ratio=0.08)
    light_mark = crop_to_square(keep_largest_mark_components(light_alpha), size=512, pad_ratio=0.08)

    dark_mark.save(out_dir / "seowiz-mark-dark.png", "PNG")
    light_mark.save(out_dir / "seowiz-mark-light.png", "PNG")

    dark_mark.resize((64, 64), Image.Resampling.LANCZOS).save(out_dir / "favicon-64.png", "PNG")
    dark_mark.resize((32, 32), Image.Resampling.LANCZOS).save(out_dir / "favicon-32.png", "PNG")
    dark_mark.save(
        out_dir / "seowiz.ico",
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )

    print("Logo assets regenerated cleanly:")
    for f in sorted(out_dir.iterdir()):
        print(f"  - {f.name} ({f.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
