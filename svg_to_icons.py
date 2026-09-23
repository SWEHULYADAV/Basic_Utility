#!/usr/bin/env python3
"""
SVG -> PNG icon pack + multi-size Windows ICO

Windows-friendly version:
- Uses resvg_py (Rust-based SVG renderer)
- Does NOT require Cairo / GTK / libcairo-2.dll
- Python 3.10-3.15 supported by resvg_py
- Keeps transparent SVG background transparent

Put this script in the SAME folder as your SVG and run:
    python svg_to_icons.py

Outputs:
    icon.png                  4096x4096
    icon.ico                  multi-resolution Windows icon
    icon_sizes/
        icon_16x16.png
        icon_20x20.png
        ...
        icon_4096x4096.png
"""

from __future__ import annotations

import io
import subprocess
import sys
from pathlib import Path


PNG_SIZES = [
    16, 20, 24, 32, 40, 48, 64, 72, 96,
    128, 144, 152, 180, 192, 256, 384, 512,
    1024, 2048, 4096,
]

# Common Windows ICO sizes. ICO's practical/standard max is 256x256.
ICO_SIZES = [16, 20, 24, 32, 40, 48, 64, 96, 128, 256]


def install_and_import():
    """Install missing dependencies into the current Python/venv."""
    missing = []

    try:
        import resvg_py  # noqa: F401
    except ImportError:
        missing.append("resvg_py")

    try:
        from PIL import Image  # noqa: F401
    except ImportError:
        missing.append("pillow")

    if missing:
        print("\nMissing packages:", ", ".join(missing))
        print("Installing automatically...\n")
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "--upgrade", *missing]
        )

    import resvg_py
    from PIL import Image

    return resvg_py, Image


resvg_py, Image = install_and_import()


def choose_svg(base_dir: Path) -> Path:
    svg_files = sorted(
        p for p in base_dir.iterdir()
        if p.is_file() and p.suffix.lower() == ".svg"
    )

    print("\nSVG files found:")
    if svg_files:
        for idx, path in enumerate(svg_files, 1):
            print(f"  {idx}. {path.name}")
    else:
        print("  (none detected)")

    while True:
        raw = input(
            "\nEnter SVG filename or number "
            "(example: icon.svg or 1): "
        ).strip().strip('"').strip("'")

        if raw.isdigit() and svg_files:
            index = int(raw)
            if 1 <= index <= len(svg_files):
                return svg_files[index - 1]
            print("[ERROR] Invalid number.")
            continue

        if not raw:
            print("[ERROR] Please enter an SVG filename.")
            continue

        name = Path(raw).name
        if not name.lower().endswith(".svg"):
            name += ".svg"

        path = base_dir / name

        if not path.is_file():
            print(f"[ERROR] File not found: {path.name}")
            continue

        return path


def render_svg(svg_path: Path, size: int) -> bytes:
    """
    Render directly from vector SVG to PNG bytes at requested pixel size.

    background=None preserves SVG transparency.
    geometric_precision gives high-quality vector geometry.
    """
    return resvg_py.svg_to_bytes(
        svg_path=str(svg_path),
        width=size,
        height=size,
        background=None,
        resources_dir=str(svg_path.parent),
        shape_rendering="geometric_precision",
        text_rendering="geometric_precision",
        image_rendering="optimize_quality",
    )


def save_png(svg_path: Path, destination: Path, size: int) -> None:
    png_bytes = render_svg(svg_path, size)
    destination.write_bytes(png_bytes)


def create_ico(svg_path: Path, ico_path: Path) -> None:
    """
    Build one multi-resolution .ico.

    Pillow creates all requested ICO frames from a high-quality 256px
    vector render. Since Windows ICO max/standard size is 256px, this is
    the correct master size for the ICO container.
    """
    master_bytes = render_svg(svg_path, 256)

    with Image.open(io.BytesIO(master_bytes)) as img:
        master = img.convert("RGBA")
        master.save(
            ico_path,
            format="ICO",
            sizes=[(s, s) for s in ICO_SIZES],
        )


def verify_png(path: Path) -> tuple[tuple[int, int], str, bool]:
    with Image.open(path) as img:
        return img.size, img.mode, ("A" in img.getbands())


def verify_ico(path: Path) -> list[tuple[int, int]]:
    sizes = []
    with Image.open(path) as img:
        n_frames = getattr(img, "n_frames", 1)
        for frame in range(n_frames):
            try:
                img.seek(frame)
                if img.size not in sizes:
                    sizes.append(img.size)
            except EOFError:
                break

        # Pillow ICO plugin exposes all embedded sizes through ico.sizes()
        ico_obj = getattr(img, "ico", None)
        if ico_obj is not None:
            try:
                sizes = sorted(ico_obj.sizes())
            except Exception:
                pass

    return sizes


def main() -> int:
    base_dir = Path(__file__).resolve().parent

    print("=" * 68)
    print(" SVG -> TRANSPARENT PNG ICON PACK + MULTI-SIZE WINDOWS ICO")
    print("=" * 68)
    print(f"Folder : {base_dir}")
    print(f"Python : {sys.version.split()[0]}")
    print(f"Renderer: resvg_py {getattr(resvg_py, '__version__', 'unknown')}")

    svg_path = choose_svg(base_dir)

    output_dir = base_dir / "icon_sizes"
    output_dir.mkdir(parents=True, exist_ok=True)

    print(f"\nSource: {svg_path.name}")
    print("\nRendering PNGs directly from SVG...")

    for size in PNG_SIZES:
        output = output_dir / f"icon_{size}x{size}.png"
        save_png(svg_path, output, size)
        print(f"  [OK] {size:4}x{size:<4} -> {output.name}")

    # Main 4K icon.png
    main_png = base_dir / "icon.png"
    save_png(svg_path, main_png, 4096)

    # Multi-resolution Windows icon.ico
    ico_path = base_dir / "icon.ico"
    create_ico(svg_path, ico_path)

    # Verification
    png_size, png_mode, png_alpha = verify_png(main_png)
    ico_sizes = verify_ico(ico_path)

    print("\n" + "=" * 68)
    print(" DONE")
    print("=" * 68)
    print(f"Main PNG : {main_png}")
    print(f"           {png_size[0]}x{png_size[1]} | {png_mode}")
    print(f"Alpha BG : {'YES - transparent supported' if png_alpha else 'NO'}")
    print(f"ICO      : {ico_path}")
    if ico_sizes:
        print(
            "ICO sizes : "
            + ", ".join(f"{w}x{h}" for w, h in ico_sizes)
        )
    print(f"PNG pack : {output_dir}")
    print(f"PNG count: {len(PNG_SIZES)}")
    print("\nOriginal SVG was NOT modified.")

    input("\nPress Enter to exit...")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("\nCancelled.")
        raise SystemExit(130)
    except subprocess.CalledProcessError as exc:
        print(f"\n[ERROR] pip install failed with exit code {exc.returncode}.")
        print("Try manually:")
        print("  python -m pip install --upgrade pillow resvg_py")
        input("\nPress Enter to exit...")
        raise SystemExit(1)
    except Exception as exc:
        print(f"\n[ERROR] {type(exc).__name__}: {exc}")
        print("\nManual dependency command:")
        print("  python -m pip install --upgrade pillow resvg_py")
        input("\nPress Enter to exit...")
        raise SystemExit(1)
