"""Shrink GIFs and JPEGs so the desk display can play them.

Usage:  python prepare_media.py [<input folder> <output folder>]
        (no folders given: media/originals -> media/for_sd in the project)

Each GIF is written twice: <output>/name.gif fits 216x160 (the GIF box of
the themed layout) and <output>/full/name.gif fits 480x320 (used in
full-screen mode). Pictures become one 480x320 baseline JPEG. Aspect ratio,
GIF frame timing and looping are kept; nothing is enlarged. Copy everything
in the output folder (including "full") into /media on the SD card.
"""
import sys
from pathlib import Path
from PIL import Image, ImageSequence


def fit(w, h, max_w, max_h):
    s = min(max_w / w, max_h / h, 1.0)
    return max(1, int(w * s)), max(1, int(h * s))


def do_gif(src, dst, max_w, max_h):
    im = Image.open(src)
    size = fit(*im.size, max_w, max_h)
    frames, durations = [], []
    for fr in ImageSequence.Iterator(im):
        durations.append(fr.info.get("duration", im.info.get("duration", 100)))
        frames.append(fr.convert("RGBA").resize(size, Image.LANCZOS).convert(
            "P", palette=Image.ADAPTIVE, colors=256))
    frames[0].save(dst, save_all=True, append_images=frames[1:], duration=durations,
                   loop=im.info.get("loop", 0), disposal=1, optimize=False)
    return im.size, size, len(frames)


def do_jpg(src, dst, max_w, max_h):
    im = Image.open(src).convert("RGB")
    size = fit(*im.size, max_w, max_h)
    # Baseline (not progressive) JPEG: the board's decoder can't do progressive.
    im.resize(size, Image.LANCZOS).save(dst, "JPEG", quality=90, progressive=False)
    return im.size, size, 1


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        media = Path(__file__).resolve().parent.parent / "media"
        args = [media / "originals", media / "for_sd"]
    if len(args) != 2:
        sys.exit(__doc__)
    if not Path(args[0]).is_dir():
        sys.exit(f"Input folder not found: {args[0]}")
    src_dir, out_dir = Path(args[0]), Path(args[1])
    (out_dir / "full").mkdir(parents=True, exist_ok=True)
    for src in sorted(src_dir.iterdir()):
        ext = src.suffix.lower()
        if ext == ".gif":
            jobs = [(do_gif, out_dir / src.name, 216, 160),
                    (do_gif, out_dir / "full" / src.name, 480, 320)]
        elif ext in (".jpg", ".jpeg", ".png", ".webp"):
            jobs = [(do_jpg, out_dir / (src.stem + ".jpg"), 480, 320)]
        else:
            continue
        for fn, dst, max_w, max_h in jobs:
            try:
                old, new, n = fn(src, dst, max_w, max_h)
                kb = dst.stat().st_size // 1024
                where = "full/" if dst.parent.name == "full" else ""
                print(f"{where}{dst.name}: {old[0]}x{old[1]} -> {new[0]}x{new[1]}, {n} frame(s), {kb} KB")
                if kb > 6 * 1024:
                    print("  warning: over 6 MB, the board will skip it; trim frames")
            except Exception as e:
                print(f"{src.name}: failed ({e})")


if __name__ == "__main__":
    main()
