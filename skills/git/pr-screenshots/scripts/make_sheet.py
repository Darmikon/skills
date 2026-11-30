#!/usr/bin/env python3
r"""Put several pictures side by side in one labelled image, for a pull request.

Each cell is "Label=path" (split on the last "=", so a label may contain one). The pictures are
scaled to one height, placed left to right on a light background, and each gets its label above it,
wrapped to the picture's width in at most two lines. See-through parts are shown on white, a
turned phone photo is stood upright, and the sheet is always written as a PNG.

    python3 -E make_sheet.py --out 01-paywall.png -- \
        'Paywall, dark - before=shots/01-paywall-before.png' \
        'Paywall, dark - after=shots/01-paywall-after.png'

Needs Pillow: `brew install pillow` for Homebrew's Python, else `python3 -m pip install --user pillow`.
"""
import argparse
import errno
import os
import secrets
import sys
from pathlib import Path

try:
    from PIL import Image, ImageColor, ImageDraw, ImageFont, ImageOps
except ImportError:
    sys.exit("Pillow is missing: brew install pillow for Homebrew's Python, else python3 -m pip install --user pillow")

FONT_CANDIDATES = (
    "/System/Library/Fonts/Helvetica.ttc",  # macOS
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",  # most Linux
    "C:/Windows/Fonts/arial.ttf",  # Windows
)
FONT_SIZE = 26
LINE_GAP = 6
TOP = 18
BOTTOM = 20
MAX_LINES = 2
MAX_HEIGHT = 4000
MAX_PAD = 200
MAX_WIDTH = 30000
MAX_PIXELS = 60_000_000
ELLIPSIS = "…"
INK_ON_LIGHT = (20, 20, 20)
INK_ON_DARK = (235, 235, 235)
OUT_OF_MEMORY = "out of memory building the sheet: {}; use a smaller --height or fewer cells"
WIDE_MODES = ("I", "I;16", "I;16B", "I;16L", "I;16N")


def load_font(size: int):
    for candidate in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size)
    except TypeError:  # Pillow before 10.1 takes no size
        return ImageFont.load_default()


def at_least(minimum: int, maximum: int = None):
    def check(text: str) -> int:
        try:
            value = int(text)
        except ValueError:
            raise argparse.ArgumentTypeError(f"invalid integer value: {text!r}") from None
        if value < minimum:
            raise argparse.ArgumentTypeError(f"must be at least {minimum}, got {value}")
        if maximum is not None and value > maximum:
            raise argparse.ArgumentTypeError(f"must be at most {maximum}, got {value}")
        return value

    return check


def colour(text: str):
    try:
        rgb = ImageColor.getrgb(text)
    except ValueError:
        rgb = ()
    if not rgb or not all(0 <= channel <= 255 for channel in rgb):
        raise argparse.ArgumentTypeError(f"not a colour: {text!r}")
    return rgb


def parse_cell(text: str):
    if "=" not in text:
        sys.exit(f'a cell is "Label=path", got: {text}')
    label, path = text.rsplit("=", 1)
    try:
        file = Path(path).expanduser()
    except RuntimeError:  # ~user that does not exist
        sys.exit(f"no such picture: {path}")
    try:
        found = file.is_file()
    except (OSError, ValueError):  # Python 3.9-3.12 raise on a name too long
        found = False
    if not found:
        sys.exit(f"no such picture: {file}")
    return label.strip(), file


def read_picture(file: Path) -> Image.Image:
    """Open and fully read a picture, stood upright by its EXIF orientation, as 8-bit RGB on white."""
    try:
        with Image.open(file) as image:
            image.load()
            return on_white(eight_bit(ImageOps.exif_transpose(image)))
    except MemoryError:
        raise
    except Exception:  # a broken file fails in many ways (bad EXIF is a SyntaxError)
        sys.exit(f"cannot read picture: {file}")


def eight_bit(image: Image.Image) -> Image.Image:
    """Bring 16- and 32-bit pictures to 8-bit grey keeping the tone; convert() alone clips them to white."""
    if image.mode in WIDE_MODES:
        return image.convert("I").point(lambda value: value / 256).convert("L")
    return image


def on_white(image: Image.Image) -> Image.Image:
    """Lay the picture on white, so its see-through parts do not turn black."""
    rgba = image.convert("RGBA")
    base = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    return Image.alpha_composite(base, rgba).convert("RGB")


def fit(draw, text: str, font, width: int, mark: bool) -> str:
    """Cut text until it (with an ellipsis when cut or when mark is set) fits width; nothing if no ellipsis fits."""
    if not mark and draw.textlength(text, font=font) <= width:
        return text
    if draw.textlength(ELLIPSIS, font=font) > width:
        return ""
    fits, too_long = 0, len(text) + 1  # the longest prefix that fits, found by halving: a long word stays fast
    while too_long - fits > 1:
        middle = (fits + too_long) // 2
        if draw.textlength(text[:middle] + ELLIPSIS, font=font) <= width:
            fits = middle
        else:
            too_long = middle
    return text[:fits].rstrip() + ELLIPSIS


def wrap(draw, text: str, font, width: int) -> list:
    """Split text into at most MAX_LINES lines no wider than width; a cut ends with an ellipsis."""
    lines, current = [], ""
    for word in text.split():
        trial = f"{current} {word}".strip()
        if not current or draw.textlength(trial, font=font) <= width:
            current = trial
        else:
            lines.append(current)
            current = word
            if len(lines) == MAX_LINES:  # a third line starts: enough to know the label is cut
                break
    if current:
        lines.append(current)
    cut = len(lines) > MAX_LINES
    lines = lines[:MAX_LINES]
    return [fit(draw, line, font, width, cut and i == len(lines) - 1) for i, line in enumerate(lines)]


def luminance(rgb) -> float:
    """WCAG relative luminance of an sRGB colour."""
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (v / 255 for v in rgb[:3])]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def ink(background) -> tuple:
    """The label colour of the two with the higher WCAG contrast against the background."""
    back = luminance(background)

    def contrast(colour):
        light, dark = sorted((luminance(colour), back), reverse=True)
        return (light + 0.05) / (dark + 0.05)

    return max((INK_ON_LIGHT, INK_ON_DARK), key=contrast)


def same_file(a: Path, b: Path) -> bool:
    if os.path.realpath(a) == os.path.realpath(b):
        return True
    try:
        return os.path.samefile(a, b)
    except (OSError, ValueError):
        return False


def write_png(sheet: Image.Image, out: Path, target: Path, size: str) -> None:
    """Write next to the target and move into place, so a failed or stopped write keeps an earlier sheet."""
    temp, moved = None, False
    try:
        if target.is_dir():
            raise IsADirectoryError(errno.EISDIR, "is a folder")
        head = os.fsencode(target.name)[:200].decode(sys.getfilesystemencoding(), "ignore")
        name = target.with_name(f".{head}.{secrets.token_hex(4)}.tmp")
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(name, "xb") as handle:
            temp = name
            sheet.save(handle, format="PNG", optimize=True)
        os.replace(temp, target)
        moved = True
    except MemoryError:
        sys.exit(OUT_OF_MEMORY.format(size))
    except (OSError, ValueError) as error:
        sys.exit(f"cannot write the sheet: {out}: {getattr(error, 'strerror', None) or error}")
    finally:
        if temp is not None and not moved:
            remove(temp)


def remove(path: Path) -> None:
    try:
        path.unlink()
    except OSError:
        pass


def main() -> None:
    try:
        build()
    except MemoryError:  # anywhere else: still one line
        sys.exit(OUT_OF_MEMORY.format("unknown size"))


def build() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("cells", nargs="+", help='one or more "Label=path"')
    parser.add_argument("--out", required=True, help="the PNG to write")
    parser.add_argument(
        "--height", type=at_least(1, MAX_HEIGHT), default=900, help="height of every picture (default 900, at most 4000)"
    )
    parser.add_argument(
        "--pad", type=at_least(0, MAX_PAD), default=24, help="gap around and between pictures (default 24, at most 200)"
    )
    parser.add_argument("--background", type=colour, default="#ececec", help="sheet colour (default #ececec)")
    args = parser.parse_args()
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:  # a path the terminal cannot show must not crash the last line
        reconfigure(errors="backslashreplace")

    try:
        out = Path(args.out).expanduser()
    except RuntimeError as error:  # ~user that does not exist
        sys.exit(f"cannot write the sheet: {args.out}: {error}")
    target = Path(os.path.realpath(out))  # through a symlink: write the file it points to
    parsed = [parse_cell(cell) for cell in args.cells]
    for _, file in parsed:
        if same_file(target, file):
            sys.exit(f"--out would overwrite a picture: {file}")

    font = load_font(FONT_SIZE)
    measure = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    cells = []
    for label, file in parsed:
        image = read_picture(file)
        width = max(1, round(image.width * args.height / image.height))
        cells.append((wrap(measure, label, font, width), image, width))

    lines = max(1, max(len(label_lines) for label_lines, _, _ in cells))
    band = TOP + lines * FONT_SIZE + (lines - 1) * LINE_GAP + BOTTOM
    total_width = sum(width for _, _, width in cells) + args.pad * (len(cells) + 1)
    total_height = band + args.height + args.pad
    size = f"{total_width}x{total_height}"
    if total_width > MAX_WIDTH or total_width * total_height > MAX_PIXELS:
        sys.exit(f"sheet too large: {size}; use a smaller --height or fewer cells")

    try:
        sheet = Image.new("RGB", (total_width, total_height), args.background)
        draw = ImageDraw.Draw(sheet)
        fill = ink(args.background)
        x = args.pad
        for label_lines, image, width in cells:
            for i, line in enumerate(label_lines):
                draw.text((x, TOP + i * (FONT_SIZE + LINE_GAP)), line, fill=fill, font=font)
            sheet.paste(image.resize((width, args.height), Image.LANCZOS), (x, band))
            x += width + args.pad
    except MemoryError:
        sys.exit(OUT_OF_MEMORY.format(size))
    write_png(sheet, out, target, size)
    print(f"{out}  {sheet.width}x{sheet.height}  {target.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
