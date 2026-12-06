#!/usr/bin/env python3
"""
make_thumbs.py
==============
Build step for the website. It is run automatically by GitHub every time the
site is published (see .github/workflows/deploy.yml), so you normally never
run it yourself. It can also be run by hand on your own computer:

    python3 make_thumbs.py            (Windows:  py make_thumbs.py)
    python3 make_thumbs.py --force    (rebuild every thumbnail)

What it does
  1. Reads live.html, film.html and index.html and finds every photo from
     images/live and images/film (your 2048px web exports).
  2. Creates two small versions of each photo in a "thumbs" folder:
         images/live/thumbs/xxx-720.jpg   and   images/live/thumbs/xxx-1280.jpg
  3. Rewrites the <img> tags so the gallery grid loads the small versions
     (the browser picks the right size for each screen) while the lightbox
     still opens your full 2048px photo. It also writes every photo's
     width and height into the tag, so the page no longer jumps around
     while images load.
  4. Gives styles.css and script.js a version code based on their contents
     (styles.css?v=1a2b3c4d) in every page, so visitors' browsers always
     fetch the newest copy after you change them. No more manual numbers.

Your original photos are never modified.
"""

import hashlib
import os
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
PAGES = ["live.html", "film.html", "index.html"]

WIDTHS = (720, 1280)                 # thumbnail widths in pixels
QUALITY = {720: 78, 1280: 80}        # JPEG quality per size

# Tells the browser how wide a gallery photo is on screen so it can pick the right
# file. It mirrors the gallery columns in styles.css:
#   up to 600px wide: 1 column | up to 900px: 2 | up to 1200px: 3 | wider: 4
# A single photo can override this with its own data-sizes="..." attribute
# (used for the cards and the "Selected work" strip on the home page).
# Add the attribute data-no-thumbs to a photo that must stay full size (the hero).
SIZES = "(max-width: 600px) 100vw, (max-width: 900px) 50vw, (max-width: 1200px) 33vw, 25vw"
# --------------------------------------------------------------------

IMG_TAG = re.compile(r"<img\b[^>]*>", re.I)
ORIGINAL = re.compile(r"^images/(live|film)/([^/]+)\.jpe?g$", re.I)
RESAMPLE = getattr(getattr(Image, "Resampling", Image), "LANCZOS")


ATTR = re.compile(r'([^\s=<>"/]+)(?:="([^"]*)")?')


def parse_attrs(tag):
    """[(name, value-or-None), ...] in the order they appear in the <img> tag."""
    inner = tag[len("<img"):].rstrip(">").rstrip("/")
    return [(m.group(1), m.group(2)) for m in ATTR.finditer(inner)]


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
    attrs = parse_attrs(tag)
    d = dict(attrs)
    if "data-no-thumbs" in d:
        return tag                                   # e.g. the hero image: keep full size

    original = d.get("data-full") or d.get("src")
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
    sizes = d.get("data-sizes") or SIZES

    stats["photos"] += 1
    stats["orig_bytes"] += orig_path.stat().st_size
    stats["thumb_bytes"] += (thumbs_dir / first_name).stat().st_size

    # keep every other attribute (alt, class, loading, data-sizes ...) exactly as written
    skip = {"src", "srcset", "sizes", "data-full", "width", "height"}
    rest = [(k, v) for k, v in attrs if k not in skip]
    names = {k for k, _ in rest}
    if "loading" not in names:
        rest.append(("loading", "lazy"))
    if "decoding" not in names:
        rest.append(("decoding", "async"))

    parts = [
        f'src="{base}/{first_name}"',
        f'srcset="{srcset}"',
        f'sizes="{sizes}"',
        f'data-full="{original}"',
        f'width="{first_w}"',
        f'height="{first_h}"',
    ]
    parts += [k if v is None else f'{k}="{v}"' for k, v in rest]
    return "<img " + " ".join(parts) + ">"


def fingerprints():
    """A short code taken from the contents of styles.css and script.js."""
    codes = {}
    for name in ("styles.css", "script.js"):
        p = ROOT / name
        if p.exists():
            codes[name] = hashlib.sha1(p.read_bytes()).hexdigest()[:8]
    return codes


def apply_fingerprints(text, codes):
    """styles.css -> styles.css?v=1a2b3c4d (the code changes only when the file changes)."""
    def sub(m):
        name = m.group(1)
        return f"{name}?v={codes[name]}" if name in codes else m.group(0)
    return re.sub(r'(styles\.css|script\.js)(?:\?v=[\w.-]*)?(?=")', sub, text)


def main():
    force = "--force" in sys.argv
    in_actions = os.environ.get("GITHUB_ACTIONS") == "true"
    stats = {"photos": 0, "created": 0, "skipped": 0, "orig_bytes": 0, "thumb_bytes": 0, "missing": []}
    changed_pages = []
    codes = fingerprints()

    for path in sorted(ROOT.glob("*.html")):
        with open(path, "r", encoding="utf-8", newline="") as f:
            raw = f.read()
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")

        new_text = text
        if path.name in PAGES:
            new_text = IMG_TAG.sub(lambda m: convert(m.group(0), force, stats), new_text)
        new_text = apply_fingerprints(new_text, codes)

        if new_text != text:
            if crlf:
                new_text = new_text.replace("\n", "\r\n")
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(new_text)
            changed_pages.append(path.name)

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
    if not in_actions and (changed_pages or stats["created"]):
        print("\nRunning by hand: upload the new 'thumbs' folders and the changed pages to GitHub.")


if __name__ == "__main__":
    main()
