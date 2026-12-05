#!/usr/bin/env python3
"""
make_thumbs.py
==============
Run this in the same folder as index.html (the root of your website).

What it does
  1. Reads live.html and film.html and finds every gallery photo
     (images/live/xxx.jpg and images/film/xxx.jpg: your 2048px web exports).
  2. Creates two small versions of each photo in a "thumbs" folder:
         images/live/thumbs/xxx-720.jpg   and   images/live/thumbs/xxx-1280.jpg
  3. Rewrites the <img> tags so the gallery grid loads the small versions
     (the browser picks the right size for each screen) while the lightbox
     still opens your full 2048px photo. It also writes every photo's
     width and height into the tag, so the page no longer jumps around
     while images load.

It is safe to run again whenever you add photos: thumbnails that already
exist are skipped, and tags that were already converted are left alone.
Your original photos are never modified.

Usage:   python3 make_thumbs.py            (Windows:  py make_thumbs.py)
         python3 make_thumbs.py --force    (rebuild every thumbnail)
"""

import re
import sys
from pathlib import Path

try:
    from PIL import Image, ImageFilter, ImageOps
except ImportError:
    sys.exit(
        "This script needs the Pillow library. Install it once with:\n"
        "  Mac:      pip3 install Pillow\n"
        "  Windows:  py -m pip install Pillow\n"
        "then run the script again."
    )

# ----------------------------- settings -----------------------------
ROOT = Path(__file__).resolve().parent
PAGES = ["live.html", "film.html"]

WIDTHS = (720, 1280)                 # thumbnail widths in pixels
QUALITY = {720: 78, 1280: 80}        # JPEG quality per size

# Tells the browser how wide the photo is on screen so it can pick the right
# file. It mirrors the gallery columns in styles.css:
#   up to 400px wide: 1 column | up to 800px: 2 columns | up to 1000px: 3 | wider: 4
# If you change the number of columns in the CSS, update this line and run
# the script again (no --force needed).
SIZES = "(max-width: 400px) 100vw, (max-width: 800px) 50vw, (max-width: 1000px) 33vw, 25vw"
# --------------------------------------------------------------------

IMG_TAG = re.compile(r"<img\b[^>]*>", re.I)
ORIGINAL = re.compile(r"^images/(live|film)/([^/]+)\.jpe?g$", re.I)
RESAMPLE = getattr(getattr(Image, "Resampling", Image), "LANCZOS")


def attr(tag, name):
    m = re.search(r'(?<![\w-])' + re.escape(name) + r'="([^"]*)"', tag)
    return m.group(1) if m else None


def make_variants(orig_path, thumbs_dir, stem, force, stats):
    """Create the thumbnails for one photo. Returns [(width, height, filename), ...]."""
    with Image.open(orig_path) as src:
        icc = src.info.get("icc_profile")
        im = ImageOps.exif_transpose(src)
        if im.mode != "RGB":
            im = im.convert("RGB")
        full_w, full_h = im.size

        widths = [w for w in WIDTHS if w <= full_w] or [full_w]   # never enlarge
        variants = []
        for w in widths:
            h = max(1, round(full_h * w / full_w))
            name = f"{stem}-{w}.jpg"
            out = thumbs_dir / name
            stale = (not out.exists()) or out.stat().st_mtime < orig_path.stat().st_mtime
            if force or stale:
                small = im if w == full_w else im.resize((w, h), RESAMPLE)
                if w != full_w:
                    # a light sharpen to make up for the softness of downsizing
                    small = small.filter(ImageFilter.UnsharpMask(radius=0.7, percent=45, threshold=2))
                small.save(
                    out, "JPEG",
                    quality=QUALITY.get(w, 78), optimize=True, progressive=True,
                    icc_profile=icc,
                )
                stats["created"] += 1
            else:
                stats["skipped"] += 1
            variants.append((w, h, name))
        return variants


def convert(tag, force, stats):
    src = attr(tag, "src")
    original = attr(tag, "data-full") or src
    m = ORIGINAL.match(original or "")
    if not m:
        return tag                                   # not a gallery photo: leave untouched

    folder, stem = m.group(1), m.group(2)
    orig_path = ROOT / original
    if not orig_path.exists():
        stats["missing"].append(original)
        return tag

    thumbs_dir = orig_path.parent / "thumbs"
    thumbs_dir.mkdir(exist_ok=True)
    variants = make_variants(orig_path, thumbs_dir, stem, force, stats)

    base = f"images/{folder}/thumbs"
    first_w, first_h, first_name = variants[0]
    srcset = ", ".join(f"{base}/{name} {w}w" for w, h, name in variants)

    stats["photos"] += 1
    stats["orig_bytes"] += orig_path.stat().st_size
    stats["thumb_bytes"] += (thumbs_dir / first_name).stat().st_size

    alt = attr(tag, "alt")
    loading = attr(tag, "loading") or "lazy"
    new = (
        f'<img src="{base}/{first_name}" srcset="{srcset}" sizes="{SIZES}" '
        f'data-full="{original}" width="{first_w}" height="{first_h}"'
    )
    if alt is not None:
        new += f' alt="{alt}"'
    new += f' loading="{loading}" decoding="async">'
    return new


def bump_versions(text):
    """styles.css?v=5 -> ?v=6 (same for script.js) so browsers fetch the fresh files."""
    return re.sub(
        r"((?:styles\.css|script\.js)\?v=)(\d+)",
        lambda m: m.group(1) + str(int(m.group(2)) + 1),
        text,
    )


def main():
    force = "--force" in sys.argv
    stats = {"photos": 0, "created": 0, "skipped": 0, "orig_bytes": 0, "thumb_bytes": 0, "missing": []}
    changed_pages = []

    for page in PAGES:
        path = ROOT / page
        if not path.exists():
            print(f"  ! {page} not found next to this script, skipping")
            continue

        with open(path, "r", encoding="utf-8", newline="") as f:
            raw = f.read()
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")

        new_text = IMG_TAG.sub(lambda m: convert(m.group(0), force, stats), text)

        if new_text != text:
            new_text = bump_versions(new_text)
            if crlf:
                new_text = new_text.replace("\n", "\r\n")
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(new_text)
            changed_pages.append(page)

    print()
    print(f"Photos processed:      {stats['photos']}")
    print(f"Thumbnails created:    {stats['created']}   (already existed: {stats['skipped']})")
    if stats["photos"]:
        mb = lambda b: b / 1024 / 1024
        print(f"Grid download (small): {mb(stats['thumb_bytes']):.1f} MB instead of {mb(stats['orig_bytes']):.1f} MB")
    print(f"Pages updated:         {', '.join(changed_pages) if changed_pages else 'none (already up to date)'}")
    if stats["missing"]:
        print("\nThese photos are referenced in the HTML but were not found, so they were left as they are:")
        for name in stats["missing"]:
            print("   -", name)
    if changed_pages or stats["created"]:
        print("\nNow upload: the new 'thumbs' folders (inside images/live and images/film),")
        print("then the updated page(s). Upload the thumbs first.")


if __name__ == "__main__":
    main()
