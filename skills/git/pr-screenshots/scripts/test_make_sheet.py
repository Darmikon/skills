"""Tests for make_sheet.py.

Run from the repository root:
    python3 -B -I -m unittest discover -s skills/git/pr-screenshots/scripts -p 'test_*.py'
"""
import errno
import importlib.util
import io
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw

SCRIPT = Path(__file__).with_name("make_sheet.py")
_spec = importlib.util.spec_from_file_location("make_sheet", SCRIPT)
make_sheet = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(make_sheet)

BACKGROUND = (236, 236, 236)  # the default #ececec
ONE_LINE_BAND = 18 + 26 + 20
TWO_LINE_BAND = 18 + 26 + 6 + 26 + 20
PILLOW_MISSING = "Pillow is missing: brew install pillow for Homebrew's Python, else python3 -m pip install --user pillow"


def run(*args, env=None, cwd=None):
    return subprocess.run(
        [sys.executable, "-B", "-I", str(SCRIPT), *args], capture_output=True, text=True, env=env, cwd=cwd
    )


def font_and_measure():
    return make_sheet.load_font(make_sheet.FONT_SIZE), ImageDraw.Draw(Image.new("RGB", (1, 1)))


def opened(path):
    """Read a picture and close its file."""
    with Image.open(path) as image:
        image.load()
        return image.copy()


def has_ink(sheet, x0, x1, y0, y1, background=BACKGROUND):
    return any(sheet.getpixel((x, y)) != background for x in range(x0, x1) for y in range(y0, y1))


class MakeSheet(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def picture(self, name, size, color, mode="RGB"):
        path = self.dir / name
        Image.new(mode, size, color).save(path)
        return path

    def assertCleanFailure(self, result, code, text=None):
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        if text is not None:
            self.assertIn(text, result.stderr)

    # layout

    def test_pictures_side_by_side_at_one_height(self):
        a = self.picture("a.png", (100, 200), "red")
        b = self.picture("b.png", (200, 100), "blue")
        c = self.picture("c.png", (300, 300), "green")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "100", "--pad", "10", f"A={a}", f"B={b}", f"C={c}")
        self.assertEqual(result.returncode, 0, result.stderr)
        sheet = opened(out).convert("RGB")
        self.assertEqual(sheet.size, (50 + 200 + 100 + 4 * 10, ONE_LINE_BAND + 100 + 10))
        self.assertEqual(sheet.getpixel((10 + 25, ONE_LINE_BAND + 50)), (255, 0, 0))
        self.assertEqual(sheet.getpixel((10 + 50 + 10 + 100, ONE_LINE_BAND + 50)), (0, 0, 255))

    def test_first_picture_starts_exactly_at_pad_and_band(self):
        a = self.picture("a.png", (100, 100), "red")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "100", "--pad", "10", f"A={a}")
        self.assertEqual(result.returncode, 0, result.stderr)
        sheet = opened(out).convert("RGB")
        self.assertEqual(sheet.getpixel((10, ONE_LINE_BAND)), (255, 0, 0))
        self.assertEqual(sheet.getpixel((9, ONE_LINE_BAND)), BACKGROUND)
        self.assertEqual(sheet.getpixel((10, ONE_LINE_BAND - 1)), BACKGROUND)

    def test_each_picture_has_its_label_above_it(self):
        a = self.picture("a.png", (100, 100), "red")
        b = self.picture("b.png", (100, 100), "blue")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "100", "--pad", "10", f"Ab={a}", f"Cd={b}")
        self.assertEqual(result.returncode, 0, result.stderr)
        sheet = opened(out).convert("RGB")
        self.assertTrue(has_ink(sheet, 10, 110, 0, ONE_LINE_BAND), "no label above picture A")
        self.assertTrue(has_ink(sheet, 120, 220, 0, ONE_LINE_BAND), "no label above picture B")

    def test_band_is_as_tall_as_the_tallest_label(self):
        a = self.picture("a.png", (100, 100), "red")
        b = self.picture("b.png", (100, 100), "blue")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "100", "--pad", "10", f"{'word ' * 40}={a}", f"B={b}")
        self.assertEqual(result.returncode, 0, result.stderr)
        sheet = opened(out).convert("RGB")
        self.assertEqual(sheet.height, TWO_LINE_BAND + 100 + 10)
        # the one-line cell's picture also starts below the two-line band
        self.assertEqual(sheet.getpixel((120, TWO_LINE_BAND)), (0, 0, 255))
        self.assertEqual(sheet.getpixel((120, TWO_LINE_BAND - 1)), BACKGROUND)

    def test_background_colour_is_used(self):
        a = self.picture("a.png", (50, 50), "red")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--background", "#112233", f"A={a}")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(opened(out).convert("RGB").getpixel((0, 0)), (0x11, 0x22, 0x33))

    # labels

    def test_long_label_stays_over_its_own_picture(self):
        a = self.picture("a.png", (100, 100), "red")
        b = self.picture("b.png", (100, 100), "blue")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "100", "--pad", "10", f"{'word ' * 40}={a}", f"B={b}")
        self.assertEqual(result.returncode, 0, result.stderr)
        sheet = opened(out).convert("RGB")
        self.assertTrue(has_ink(sheet, 10, 110, 0, TWO_LINE_BAND), "no label above picture A")
        self.assertFalse(has_ink(sheet, 110, 120, 0, TWO_LINE_BAND), "label ink in the gap after picture A")

    def test_one_long_word_is_cut_with_an_ellipsis_inside_its_picture(self):
        font = make_sheet.load_font(make_sheet.FONT_SIZE)
        measure = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        lines = make_sheet.wrap(measure, "Supercalifragilisticexpialidocious", font, 100)
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].endswith(make_sheet.ELLIPSIS), lines)
        self.assertGreater(len(lines[0]), 1, lines)
        self.assertLessEqual(measure.textlength(lines[0], font=font), 100)

        a = self.picture("a.png", (100, 100), "red")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "100", "--pad", "10", f"Supercalifragilisticexpialidocious={a}")
        self.assertEqual(result.returncode, 0, result.stderr)
        sheet = opened(out).convert("RGB")
        self.assertEqual(sheet.height, ONE_LINE_BAND + 100 + 10)
        self.assertTrue(has_ink(sheet, 10, 110, 0, ONE_LINE_BAND), "no label above the picture")
        self.assertFalse(has_ink(sheet, 110, 120, 0, ONE_LINE_BAND), "label ink past the picture")

    def test_label_too_narrow_for_an_ellipsis_draws_nothing(self):
        a = self.picture("a.png", (20, 100), "red")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "100", "--pad", "5", f"Wide label here={a}")
        self.assertEqual(result.returncode, 0, result.stderr)
        sheet = opened(out).convert("RGB")
        band = sheet.height - 100 - 5
        self.assertFalse(has_ink(sheet, 25, sheet.width, 0, band), "label ink past the picture")

    def test_label_may_contain_equals(self):
        shot = self.picture("shot.png", (50, 50), "red")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), f"flag=on, dark={shot}")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(out.is_file())

    # picture kinds

    def test_see_through_picture_is_laid_on_white(self):
        clear = self.picture("clear.png", (100, 100), (0, 0, 0, 0), mode="RGBA")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "100", "--pad", "10", f"Clear={clear}")
        self.assertEqual(result.returncode, 0, result.stderr)
        sheet = opened(out).convert("RGB")
        self.assertEqual(sheet.getpixel((10 + 50, ONE_LINE_BAND + 50)), (255, 255, 255))

    def assertGrey(self, path, value):
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "100", "--pad", "10", f"Grey={path}")
        self.assertEqual(result.returncode, 0, result.stderr)
        r, g, b = opened(out).convert("RGB").getpixel((10 + 50, ONE_LINE_BAND + 50))
        self.assertEqual(r, g)
        self.assertEqual(g, b)
        self.assertEqual(r, value)

    def test_16_bit_grey_keeps_its_tone(self):
        path = self.picture("grey16.png", (100, 100), 40000, mode="I;16")
        self.assertEqual(opened(path).mode, "I;16")
        self.assertGrey(path, 156)

    def test_16_bit_big_endian_grey_keeps_its_tone(self):
        path = self.picture("grey16b.tiff", (100, 100), 40000, mode="I;16B")
        self.assertEqual(opened(path).mode, "I;16B")
        self.assertGrey(path, 156)

    def test_16_bit_tone_is_the_value_over_256(self):
        for value, grey in ((0, 0), (40064, 156), (40800, 159), (65535, 255)):
            with self.subTest(value=value):
                self.assertEqual(make_sheet.eight_bit(Image.new("I;16", (4, 4), value)).getpixel((0, 0)), grey)

    def test_16_bit_little_endian_grey_keeps_its_tone(self):
        # no file format reopens as I;16L, so this one goes through eight_bit directly
        grey = make_sheet.eight_bit(Image.new("I;16L", (4, 4), 40000))
        self.assertEqual(grey.mode, "L")
        self.assertEqual(grey.getpixel((0, 0)), 156)

    def test_32_bit_grey_keeps_its_tone(self):
        path = self.picture("grey32.tiff", (100, 100), 40000, mode="I")
        self.assertEqual(opened(path).mode, "I")
        self.assertGrey(path, 156)

    def test_float_grey_is_clipped_to_8_bit(self):
        path = self.picture("float.tiff", (100, 100), 100.0, mode="F")
        self.assertEqual(opened(path).mode, "F")
        self.assertGrey(path, 100)

    def test_exif_orientation_is_applied(self):
        path = self.dir / "turned.jpg"
        exif = Image.Exif()
        exif[0x0112] = 6  # stored 200x100, shown turned a quarter: 100x200
        Image.new("RGB", (200, 100), "red").save(path, exif=exif.tobytes())
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "100", "--pad", "10", f"A={path}")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(opened(out).width, 50 + 2 * 10)

    # output

    def test_prints_path_size_and_kilobytes(self):
        a = self.picture("a.png", (50, 50), "red")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), f"A={a}")
        self.assertEqual(result.returncode, 0, result.stderr)
        match = re.fullmatch(re.escape(str(out)) + r"  (\d+)x(\d+)  (\d+) KB", result.stdout.rstrip("\n"))
        self.assertIsNotNone(match, result.stdout)
        sheet = opened(out)
        self.assertEqual((int(match[1]), int(match[2])), sheet.size)
        self.assertEqual(int(match[3]), out.stat().st_size // 1024)

    def test_output_is_png_whatever_the_extension(self):
        a = self.picture("a.png", (50, 50), "red")
        out = self.dir / "sheet.jpg"
        result = run("--out", str(out), f"A={a}")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(out.read_bytes().startswith(b"\x89PNG"))

    def test_out_into_a_missing_folder_is_made(self):
        a = self.picture("a.png", (50, 50), "red")
        out = self.dir / "new" / "deeper" / "sheet.png"
        result = run("--out", str(out), f"A={a}")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(out.is_file())

    def test_out_that_cannot_be_written_is_a_clear_error(self):
        a = self.picture("a.png", (50, 50), "red")
        folder = self.dir / "a-folder"
        folder.mkdir()
        result = run("--out", str(folder), f"A={a}")
        self.assertCleanFailure(result, 1)
        self.assertEqual(len(result.stderr.strip().splitlines()), 1, result.stderr)

    # bad input

    def test_zero_height_is_an_argument_error(self):
        shot = self.picture("shot.png", (50, 50), "red")
        result = run("--out", str(self.dir / "sheet.png"), "--height", "0", f"A={shot}")
        self.assertCleanFailure(result, 2, "must be at least 1")

    def test_height_above_4000_is_an_argument_error(self):
        shot = self.picture("shot.png", (50, 50), "red")
        result = run("--out", str(self.dir / "sheet.png"), "--height", "4001", f"A={shot}")
        self.assertCleanFailure(result, 2, "must be at most 4000")

    def test_negative_pad_is_an_argument_error(self):
        shot = self.picture("shot.png", (50, 50), "red")
        result = run("--out", str(self.dir / "sheet.png"), "--pad", "-1", f"A={shot}")
        self.assertCleanFailure(result, 2, "must be at least 0")

    def test_bad_background_is_an_argument_error(self):
        shot = self.picture("shot.png", (50, 50), "red")
        for colour in ("notacolour", ""):
            with self.subTest(colour=colour):
                result = run("--out", str(self.dir / "sheet.png"), "--background", colour, f"A={shot}")
                self.assertCleanFailure(result, 2, "--background")

    def test_missing_picture_is_a_clear_error(self):
        result = run("--out", str(self.dir / "sheet.png"), f"A={self.dir / 'nope.png'}")
        self.assertCleanFailure(result, 1, "no such picture")

    def test_unreadable_picture_is_a_clear_error(self):
        text = self.dir / "text.png"
        text.write_text("not a picture\n")
        empty = self.dir / "empty.png"
        empty.write_bytes(b"")
        whole = self.picture("whole.png", (300, 300), "red")
        truncated = self.dir / "truncated.png"
        truncated.write_bytes(whole.read_bytes()[: whole.stat().st_size // 2])
        for bad in (text, empty, truncated):
            with self.subTest(picture=bad.name):
                result = run("--out", str(self.dir / "sheet.png"), f"A={bad}")
                self.assertCleanFailure(result, 1, f"cannot read picture: {bad}")
                self.assertEqual(len(result.stderr.strip().splitlines()), 1, result.stderr)

    # exact sizes and defaults

    def test_picture_has_the_exact_width_and_reaches_the_bottom_row(self):
        a = self.picture("a.png", (100, 33), "red")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "100", "--pad", "10", f"A={a}")
        self.assertEqual(result.returncode, 0, result.stderr)
        sheet = opened(out).convert("RGB")
        self.assertEqual(sheet.size, (303 + 2 * 10, ONE_LINE_BAND + 100 + 10))
        self.assertEqual(sheet.getpixel((10 + 302, ONE_LINE_BAND + 99)), (255, 0, 0))
        self.assertEqual(sheet.getpixel((10 + 303, ONE_LINE_BAND + 99)), BACKGROUND)
        self.assertEqual(sheet.getpixel((10, ONE_LINE_BAND + 100)), BACKGROUND)

    def test_very_tall_thin_picture_is_one_pixel_wide(self):
        a = self.picture("a.png", (1, 4000), "red")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "100", "--pad", "10", f"A={a}")
        self.assertEqual(result.returncode, 0, result.stderr)
        sheet = opened(out).convert("RGB")
        self.assertEqual(sheet.width, 1 + 2 * 10)
        self.assertEqual(sheet.getpixel((10, sheet.height - 11)), (255, 0, 0))

    def test_defaults_are_height_900_and_pad_24(self):
        a = self.picture("a.png", (90, 90), "red")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), f"A={a}")
        self.assertEqual(result.returncode, 0, result.stderr)
        sheet = opened(out).convert("RGB")
        self.assertEqual(sheet.size, (900 + 2 * 24, ONE_LINE_BAND + 900 + 24))
        self.assertEqual(sheet.getpixel((24, ONE_LINE_BAND)), (255, 0, 0))
        self.assertEqual(sheet.getpixel((23, ONE_LINE_BAND)), BACKGROUND)

    # label text and position

    def test_short_label_comes_back_unchanged(self):
        font, measure = font_and_measure()
        self.assertEqual(make_sheet.wrap(measure, "Paywall, dark", font, 400), ["Paywall, dark"])

    def test_long_label_gives_two_lines_and_only_the_last_is_cut(self):
        font, measure = font_and_measure()
        lines = make_sheet.wrap(measure, "word " * 40, font, 200)
        self.assertEqual(len(lines), 2, lines)
        self.assertFalse(lines[0].endswith("…"), lines)
        self.assertTrue(lines[1].endswith("…"), lines)
        for line in lines:
            self.assertLessEqual(measure.textlength(line, font=font), 200, line)

    def test_ellipsis_is_one_character(self):
        self.assertEqual(make_sheet.ELLIPSIS, "\u2026")

    def test_label_lines_are_drawn_where_the_contract_says(self):
        # first line at (pad, 18), second line 26 + 6 lower; the band is compared pixel for pixel
        label = "word " * 40
        a = self.picture("a.png", (200, 100), "red")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "100", "--pad", "10", f"{label}={a}")
        self.assertEqual(result.returncode, 0, result.stderr)
        sheet = opened(out).convert("RGB")
        font, measure = font_and_measure()
        lines = make_sheet.wrap(measure, label, font, 200)
        self.assertEqual(len(lines), 2, lines)
        expected = Image.new("RGB", (sheet.width, TWO_LINE_BAND), BACKGROUND)
        draw = ImageDraw.Draw(expected)
        for i, line in enumerate(lines):
            draw.text((10, 18 + i * (26 + 6)), line, fill=(20, 20, 20), font=font)
        band = sheet.crop((0, 0, sheet.width, TWO_LINE_BAND))
        self.assertEqual(list(band.getdata()), list(expected.getdata()))

    # paths with ~

    def test_tilde_in_a_cell_and_in_out_is_expanded(self):
        self.picture("a.png", (50, 50), "red")
        env = {**os.environ, "HOME": str(self.dir)}
        result = run("--out", "~/made/sheet.png", "A=~/a.png", env=env, cwd=self.dir)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.dir / "made" / "sheet.png").is_file())

    def test_tilde_of_an_unknown_user_in_a_cell_is_no_such_picture(self):
        result = run("--out", str(self.dir / "sheet.png"), "A=~nosuchuser-pr-shots/a.png", cwd=self.dir)
        self.assertCleanFailure(result, 1, "no such picture: ~nosuchuser-pr-shots/a.png")
        self.assertEqual(len(result.stderr.strip().splitlines()), 1, result.stderr)

    def test_tilde_of_an_unknown_user_in_out_is_a_write_failure(self):
        a = self.picture("a.png", (50, 50), "red")
        result = run("--out", "~nosuchuser-pr-shots/sheet.png", f"A={a}", cwd=self.dir)
        self.assertCleanFailure(result, 1, "cannot write the sheet: ~nosuchuser-pr-shots/sheet.png")
        self.assertEqual(len(result.stderr.strip().splitlines()), 1, result.stderr)

    # size bounds

    def test_sheet_wider_than_30000_is_refused(self):
        a = self.picture("a.png", (30001, 1), "red")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "1", "--pad", "0", f"A={a}")
        self.assertCleanFailure(result, 1)
        self.assertEqual(
            result.stderr.strip(), "sheet too large: 30001x65; use a smaller --height or fewer cells"
        )
        self.assertFalse(out.exists())

    def test_too_large_is_refused_before_any_resize(self):
        a = self.picture("a.png", (10, 1), "red")
        argv = ["make_sheet.py", "--out", str(self.dir / "sheet.png"), "--height", "4000", "--pad", "0", f"A={a}"]
        with mock.patch.object(sys, "argv", argv), mock.patch.object(
            Image.Image, "resize", side_effect=AssertionError("resized before the size check")
        ):
            with self.assertRaises(SystemExit) as caught:
                make_sheet.main()
        self.assertEqual(caught.exception.code, "sheet too large: 40000x4064; use a smaller --height or fewer cells")

    def test_sheet_30000_wide_is_allowed(self):
        a = self.picture("a.png", (30000, 1), "red")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "1", "--pad", "0", f"A={a}")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(opened(out).width, 30000)

    def test_sheet_over_60_million_pixels_is_refused(self):
        a = self.picture("a.png", (4, 1), "red")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "4000", "--pad", "0", f"A={a}")
        self.assertCleanFailure(result, 1)
        self.assertEqual(
            result.stderr.strip(), "sheet too large: 16000x4064; use a smaller --height or fewer cells"
        )
        self.assertFalse(out.exists())

    def test_running_out_of_memory_is_one_line(self):
        a = self.picture("a.png", (50, 50), "red")
        argv = ["make_sheet.py", "--out", str(self.dir / "sheet.png"), f"A={a}"]
        for step in ("resize", "paste", "save"):
            with self.subTest(step=step):
                with mock.patch.object(sys, "argv", argv), mock.patch.object(
                    Image.Image, step, side_effect=MemoryError
                ):
                    with self.assertRaises(SystemExit) as caught:
                        make_sheet.main()
                message = caught.exception.code
                self.assertIsInstance(message, str)  # sys.exit(text): exit status 1
                self.assertIn("out of memory building the sheet: ", message)
                self.assertEqual(len(message.splitlines()), 1, message)

    def test_pad_above_200_is_an_argument_error(self):
        shot = self.picture("shot.png", (50, 50), "red")
        result = run("--out", str(self.dir / "sheet.png"), "--pad", "201", f"A={shot}")
        self.assertCleanFailure(result, 2, "must be at most 200")
        result = run("--out", str(self.dir / "sheet.png"), "--pad", "200", f"A={shot}")
        self.assertEqual(result.returncode, 0, result.stderr)

    # messages

    def test_non_number_is_an_invalid_integer(self):
        shot = self.picture("shot.png", (50, 50), "red")
        for option in ("--height", "--pad"):
            with self.subTest(option=option):
                result = run("--out", str(self.dir / "sheet.png"), option, "abc", f"A={shot}")
                self.assertCleanFailure(result, 2, f"argument {option}: invalid integer value: 'abc'")
                self.assertNotIn("check", result.stderr)

    def test_cell_without_equals_is_an_error(self):
        shot = self.picture("shot.png", (50, 50), "red")
        result = run("--out", str(self.dir / "sheet.png"), str(shot))
        self.assertCleanFailure(result, 1, 'a cell is "Label=path"')

    def test_help_keeps_the_example_line_breaks(self):
        result = run("-h")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--out 01-paywall.png -- \\\n", result.stdout)
        self.assertIn("01-paywall-before.png' \\\n", result.stdout)

    # audit 3

    def test_garbage_exif_is_cannot_read_not_a_traceback(self):
        for name in ("garbage.png", "garbage.webp"):
            with self.subTest(picture=name):
                path = self.dir / name
                Image.new("RGB", (50, 50), "red").save(path, exif=b"Exif\x00\x00GARBAGEGARBAGE")
                result = run("--out", str(self.dir / "sheet.png"), f"A={path}")
                self.assertCleanFailure(result, 1, f"cannot read picture: {path}")
                self.assertEqual(len(result.stderr.strip().splitlines()), 1, result.stderr)

    def test_failing_mode_conversion_is_cannot_read(self):
        a = self.picture("a.png", (50, 50), "red")
        argv = ["make_sheet.py", "--out", str(self.dir / "sheet.png"), f"A={a}"]
        with mock.patch.object(sys, "argv", argv), mock.patch.object(
            Image.Image, "convert", side_effect=ValueError("conversion not supported")
        ):
            with self.assertRaises(SystemExit) as caught:
                make_sheet.main()
        self.assertEqual(caught.exception.code, f"cannot read picture: {a}")

    def test_memory_error_anywhere_is_one_line(self):
        a = self.picture("a.png", (50, 50), "red")
        argv = ["make_sheet.py", "--out", str(self.dir / "sheet.png"), f"A={a}"]
        for target, name in ((Image, "open"), (make_sheet, "wrap")):
            with self.subTest(step=name):
                with mock.patch.object(sys, "argv", argv), mock.patch.object(target, name, side_effect=MemoryError):
                    with self.assertRaises(SystemExit) as caught:
                        make_sheet.main()
                message = caught.exception.code
                self.assertIsInstance(message, str)
                self.assertIn("out of memory", message)
                self.assertEqual(len(message.splitlines()), 1, message)

    def test_too_long_path_component_is_no_such_picture(self):
        long = self.dir / ("a" * 300) / "x.png"
        result = run("--out", str(self.dir / "sheet.png"), f"A={long}")
        self.assertCleanFailure(result, 1, "no such picture")

    def test_is_file_raising_like_python_3_9_to_3_12_is_no_such_picture(self):
        # before 3.13, Path.is_file raised on ENAMETOOLONG instead of returning False
        long = self.dir / ("a" * 300) / "x.png"
        error = OSError(errno.ENAMETOOLONG, "File name too long")
        with mock.patch.object(Path, "is_file", side_effect=error), mock.patch.object(
            os.path, "isfile", side_effect=error
        ):
            with self.assertRaises(SystemExit) as caught:
                make_sheet.parse_cell(f"A={long}")
        self.assertEqual(caught.exception.code, f"no such picture: {long}")

    def test_one_huge_word_label_is_fast(self):
        a = self.picture("a.png", (100, 100), "red")
        out = self.dir / "sheet.png"
        for label in ("x" * 8000, "ab " * 2700):
            with self.subTest(label=label[:5]):
                start = time.monotonic()
                result = run("--out", str(out), "--height", "100", f"{label}={a}")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertLess(time.monotonic() - start, 2.0)

    def test_fit_matches_the_one_character_at_a_time_cut(self):
        font, measure = font_and_measure()
        for text, width in (("Supercalifragilisticexpialidocious", 100), ("x" * 500, 333), ("ab cd ef gh", 60)):
            with self.subTest(text=text[:10], width=width):
                slow = text
                while slow and measure.textlength(slow + "…", font=font) > width:
                    slow = slow[:-1]
                self.assertEqual(make_sheet.fit(measure, text, font, width, True), slow.rstrip() + "…")

    def test_print_survives_a_stdout_that_cannot_encode_the_path(self):
        a = self.picture("a.png", (50, 50), "red")
        out = self.dir / "shéet-☃.png"
        argv = ["make_sheet.py", "--out", str(out), f"A={a}"]
        raw = io.BytesIO()
        ascii_out = io.TextIOWrapper(raw, encoding="ascii")
        with mock.patch.object(sys, "argv", argv), mock.patch.object(sys, "stdout", ascii_out):
            make_sheet.main()
            ascii_out.flush()
        self.assertIn(b"\\u2603", raw.getvalue())
        self.assertTrue(out.is_file())

    def test_print_works_on_a_stdout_without_reconfigure(self):
        a = self.picture("a.png", (50, 50), "red")
        out = self.dir / "sheet.png"
        argv = ["make_sheet.py", "--out", str(out), f"A={a}"]
        plain = io.StringIO()
        self.assertFalse(hasattr(plain, "reconfigure"))
        with mock.patch.object(sys, "argv", argv), mock.patch.object(sys, "stdout", plain):
            make_sheet.main()
        self.assertIn(str(out), plain.getvalue())

    def test_failed_write_keeps_the_earlier_sheet_and_leaves_no_temp_file(self):
        a = self.picture("a.png", (50, 50), "red")
        out = self.dir / "sheets" / "sheet.png"
        result = run("--out", str(out), f"A={a}")
        self.assertEqual(result.returncode, 0, result.stderr)
        good = out.read_bytes()

        def half_write(image, fp, *args, **kwargs):
            (fp.write if hasattr(fp, "write") else Path(fp).write_bytes)(b"\x89PNG half")
            raise OSError(errno.ENOSPC, "No space left on device")

        argv = ["make_sheet.py", "--out", str(out), f"A={a}"]
        for error in (OSError, MemoryError):
            with self.subTest(error=error.__name__):
                side = half_write if error is OSError else MemoryError
                with mock.patch.object(sys, "argv", argv), mock.patch.object(Image.Image, "save", side_effect=side, autospec=side is half_write):
                    with self.assertRaises(SystemExit) as caught:
                        make_sheet.main()
                self.assertIsInstance(caught.exception.code, str)
                self.assertEqual(out.read_bytes(), good)
                self.assertEqual(sorted(p.name for p in out.parent.iterdir()), ["sheet.png"])

    def test_out_that_is_a_cell_picture_is_refused(self):
        a = self.picture("a.png", (50, 50), "red")
        b = self.picture("b.png", (50, 50), "blue")
        before = a.read_bytes()
        for out in (a, self.dir / "x" / ".." / "a.png"):
            with self.subTest(out=str(out)):
                result = run("--out", str(out), f"A={a}", f"B={b}")
                self.assertCleanFailure(result, 1, "--out would overwrite a picture: ")
                self.assertEqual(len(result.stderr.strip().splitlines()), 1, result.stderr)
                self.assertEqual(a.read_bytes(), before)

    def test_label_ink_is_light_on_a_dark_background(self):
        a = self.picture("a.png", (100, 100), "red")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "100", "--pad", "10", "--background", "#000", f"Label={a}")
        self.assertEqual(result.returncode, 0, result.stderr)
        sheet = opened(out).convert("RGB")
        band = sheet.crop((10, 0, 110, ONE_LINE_BAND))
        self.assertEqual(max(max(pixel) for pixel in band.getdata()), 235)

    def test_label_ink_is_dark_on_a_light_background(self):
        a = self.picture("a.png", (100, 100), "red")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "100", "--pad", "10", "--background", "#fff", f"Label={a}")
        self.assertEqual(result.returncode, 0, result.stderr)
        band = opened(out).convert("RGB").crop((10, 0, 110, ONE_LINE_BAND))
        self.assertEqual(min(min(pixel) for pixel in band.getdata()), 20)

    def test_missing_pillow_is_one_line(self):
        code = (
            "import runpy, sys; sys.modules['PIL'] = None; sys.argv = ['make_sheet.py', '-h']; "
            f"runpy.run_path({str(SCRIPT)!r}, run_name='__main__')"
        )
        result = subprocess.run([sys.executable, "-B", "-I", "-c", code], capture_output=True, text=True)
        self.assertCleanFailure(result, 1)
        self.assertEqual(result.stderr.strip(), PILLOW_MISSING)

    def test_label_of_exactly_two_lines_has_no_ellipsis(self):
        font, measure = font_and_measure()
        width = int(max(measure.textlength(t, font=font) for t in ("aaaa bbbb", "cccc dddd"))) + 1
        self.assertEqual(make_sheet.wrap(measure, "aaaa bbbb cccc dddd", font, width), ["aaaa bbbb", "cccc dddd"])

    def test_label_whitespace_is_stripped(self):
        a = self.picture("a.png", (50, 50), "red")
        self.assertEqual(make_sheet.parse_cell(f"  Ab c \t={a}"), ("Ab c", a))

    def test_no_cells_is_an_argument_error(self):
        result = run("--out", str(self.dir / "sheet.png"))
        self.assertCleanFailure(result, 2, "cells")

    def test_no_out_is_an_argument_error(self):
        a = self.picture("a.png", (50, 50), "red")
        result = run(f"A={a}")
        self.assertCleanFailure(result, 2, "--out")

    def test_exact_pixel_bound(self):
        self.assertEqual(make_sheet.MAX_PIXELS, 60_000_000)
        a = self.picture("a.png", (100, 100), "red")
        out = self.dir / "sheet.png"
        argv = ["make_sheet.py", "--out", str(out), "--height", "100", "--pad", "0", f"A={a}"]
        area = 100 * (ONE_LINE_BAND + 100)
        with mock.patch.object(sys, "argv", argv), mock.patch.object(sys, "stdout", io.StringIO()):
            with mock.patch.object(make_sheet, "MAX_PIXELS", area):
                make_sheet.main()
            self.assertEqual(opened(out).size, (100, ONE_LINE_BAND + 100))
            out.unlink()
            with mock.patch.object(make_sheet, "MAX_PIXELS", area - 1), self.assertRaises(SystemExit) as caught:
                make_sheet.main()
        self.assertEqual(caught.exception.code, f"sheet too large: 100x{ONE_LINE_BAND + 100}; use a smaller --height or fewer cells")
        self.assertFalse(out.exists())

    def test_cell_that_is_a_folder_is_no_such_picture(self):
        folder = self.dir / "folder.png"
        folder.mkdir()
        result = run("--out", str(self.dir / "sheet.png"), f"A={folder}")
        self.assertCleanFailure(result, 1, f"no such picture: {folder}")

    # audit 4

    def test_out_that_names_no_file_is_a_write_failure(self):
        a = self.picture("a.png", (50, 50), "red")
        for out in ("", ".", "/"):
            with self.subTest(out=out):
                result = run("--out", out, f"A={a}", cwd=self.dir)
                self.assertCleanFailure(result, 1, "cannot write the sheet: ")
                self.assertEqual(len(result.stderr.strip().splitlines()), 1, result.stderr)

    def test_background_channel_out_of_range_is_an_argument_error(self):
        shot = self.picture("shot.png", (50, 50), "red")
        for colour in ("rgb(999,0,0)", "rgb(99999999999999999999,0,0)"):
            with self.subTest(colour=colour):
                result = run("--out", str(self.dir / "sheet.png"), "--background", colour, f"A={shot}")
                self.assertCleanFailure(result, 2, f"argument --background: not a colour: '{colour}'")
                self.assertEqual([l for l in result.stderr.splitlines() if "error" in l], [result.stderr.strip().splitlines()[-1]])

    def test_label_ink_has_the_higher_contrast(self):
        for background, expected in (((0, 210, 0), make_sheet.INK_ON_LIGHT), ((0, 0, 0), make_sheet.INK_ON_DARK), ((255, 255, 255), make_sheet.INK_ON_LIGHT)):
            with self.subTest(background=background):
                self.assertEqual(make_sheet.ink(background), expected)
        self.assertEqual(make_sheet.ink(make_sheet.colour("#00d200")), (20, 20, 20))

    def recorded_replace(self):
        moves, real = [], os.replace

        def replace(src, dst):
            moves.append((Path(src), Path(dst)))
            real(src, dst)

        return moves, mock.patch.object(os, "replace", side_effect=replace)

    def test_temp_file_is_in_the_output_folder_and_gone_afterwards(self):
        a = self.picture("a.png", (50, 50), "red")
        out = self.dir / "sheets" / "sheet.png"
        moves, patch = self.recorded_replace()
        with mock.patch.object(sys, "argv", ["make_sheet.py", "--out", str(out), f"A={a}"]), patch, mock.patch.object(sys, "stdout", io.StringIO()):
            make_sheet.main()
        self.assertEqual(len(moves), 1)
        temp, target = moves[0]
        self.assertEqual(os.path.realpath(temp.parent), os.path.realpath(out.parent))
        self.assertEqual(os.path.realpath(target), os.path.realpath(out))
        self.assertFalse(temp.exists())
        self.assertEqual(sorted(p.name for p in out.parent.iterdir()), ["sheet.png"])

    def test_temp_name_is_cut_by_bytes(self):
        a = self.picture("a.png", (50, 50), "red")
        out = self.dir / ("é" * 120 + ".png")  # 244 bytes in UTF-8: a valid name
        moves, patch = self.recorded_replace()
        with mock.patch.object(sys, "argv", ["make_sheet.py", "--out", str(out), f"A={a}"]), patch, mock.patch.object(sys, "stdout", io.StringIO()):
            make_sheet.main()
        temp = moves[0][0].name
        self.assertLessEqual(len(os.fsencode(temp)), 1 + 200 + 1 + 8 + 4, temp)
        temp.encode("utf-8")  # no half character left by the cut
        self.assertTrue(out.is_file())

    def test_interrupt_during_the_write_leaves_no_temp_file(self):
        a = self.picture("a.png", (50, 50), "red")
        out = self.dir / "sheets" / "sheet.png"

        def interrupted(image, fp, *args, **kwargs):
            fp.write(b"\x89PNG half")
            raise KeyboardInterrupt

        argv = ["make_sheet.py", "--out", str(out), f"A={a}"]
        with mock.patch.object(sys, "argv", argv), mock.patch.object(Image.Image, "save", side_effect=interrupted, autospec=True):
            with self.assertRaises(KeyboardInterrupt):
                make_sheet.main()
        self.assertEqual(list(out.parent.iterdir()), [])

    def test_out_through_a_symlink_writes_its_target(self):
        a = self.picture("a.png", (50, 50), "red")
        real = self.picture("real.png", (5, 5), "blue")
        link = self.dir / "link.png"
        link.symlink_to(real)
        result = run("--out", str(link), f"A={a}")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(link.is_symlink())
        self.assertEqual(opened(real).width, 900 + 2 * 24)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), ["a.png", "link.png", "real.png"])

    def test_out_that_is_a_folder_or_links_to_one_is_refused(self):
        a = self.picture("a.png", (50, 50), "red")
        folder = self.dir / "folder"
        folder.mkdir()
        link = self.dir / "folder-link"
        link.symlink_to(folder)
        for out in (folder, link):
            with self.subTest(out=out.name):
                result = run("--out", str(out), f"A={a}")
                self.assertCleanFailure(result, 1, f"cannot write the sheet: {out}")
                self.assertEqual(len(result.stderr.strip().splitlines()), 1, result.stderr)
                self.assertEqual(list(folder.iterdir()), [])
        self.assertTrue(link.is_symlink())

    def test_old_pillow_without_a_font_size_gets_the_plain_default(self):
        plain = object()

        def load_default(*args):
            if args:
                raise TypeError("load_default() takes 0 positional arguments but 1 was given")
            return plain

        with mock.patch.object(make_sheet.ImageFont, "truetype", side_effect=OSError), mock.patch.object(
            make_sheet.ImageFont, "load_default", side_effect=load_default
        ):
            self.assertIs(make_sheet.load_font(26), plain)

    def test_broken_pillow_is_one_line(self):
        fake = self.dir / "fake"
        (fake / "PIL").mkdir(parents=True)
        (fake / "PIL" / "__init__.py").write_text("")
        (fake / "PIL" / "Image.py").write_text("raise ImportError('dlopen(_imaging.so): symbol not found')\n")
        code = (
            f"import runpy, sys; sys.path.insert(0, {str(fake)!r}); sys.argv = ['make_sheet.py', '-h']; "
            f"runpy.run_path({str(SCRIPT)!r}, run_name='__main__')"
        )
        result = subprocess.run([sys.executable, "-B", "-I", "-c", code], capture_output=True, text=True)
        self.assertCleanFailure(result, 1)
        self.assertEqual(result.stderr.strip(), PILLOW_MISSING)

    def test_all_empty_labels_keep_a_one_line_band(self):
        a = self.picture("a.png", (100, 100), "red")
        b = self.picture("b.png", (100, 100), "blue")
        out = self.dir / "sheet.png"
        result = run("--out", str(out), "--height", "100", "--pad", "10", f"={a}", f"   ={b}")
        self.assertEqual(result.returncode, 0, result.stderr)
        sheet = opened(out).convert("RGB")
        self.assertEqual(sheet.height, ONE_LINE_BAND + 100 + 10)
        self.assertFalse(has_ink(sheet, 0, sheet.width, 0, ONE_LINE_BAND))


    # audit 5

    def test_cut_last_line_that_fits_whole_with_its_ellipsis_keeps_every_character(self):
        font, measure = font_and_measure()
        width = int(max(measure.textlength(t, font=font) for t in ("aaaa bbbb", "cccc dddd\u2026"))) + 1
        for wider in ("aaaa bbbb cccc", "cccc dddd eeee"):
            self.assertGreater(measure.textlength(wider, font=font), width, wider)
        self.assertEqual(make_sheet.wrap(measure, "aaaa bbbb cccc dddd eeee", font, width), ["aaaa bbbb", "cccc dddd\u2026"])

    def test_failed_move_into_place_leaves_no_temp_file_and_is_one_line(self):
        a = self.picture("a.png", (50, 50), "red")
        out = self.dir / "sheets" / "sheet.png"
        code = (
            "import errno, os, runpy, sys\n"
            "def refuse(src, dst):\n"
            "    raise OSError(errno.EXDEV, 'Invalid cross-device link')\n"
            "os.replace = refuse\n"
            f"sys.argv = ['make_sheet.py', '--out', {str(out)!r}, {'A=' + str(a)!r}]\n"
            f"runpy.run_path({str(SCRIPT)!r}, run_name='__main__')\n"
        )
        result = subprocess.run([sys.executable, "-B", "-I", "-c", code], capture_output=True, text=True)
        self.assertCleanFailure(result, 1, f"cannot write the sheet: {out}: Invalid cross-device link")
        self.assertEqual(len(result.stderr.strip().splitlines()), 1, result.stderr)
        self.assertEqual(list(out.parent.iterdir()), [])

    def test_tab_or_newline_in_a_caption_wraps_like_a_space(self):
        font, measure = font_and_measure()
        spaced = "Paywall signed out dark theme on a small phone"
        for odd in ("Paywall\tsigned out\ndark theme on\r\na small\t\tphone", "Paywall signed\nout dark\ttheme on a small phone"):
            for width in (120, 250, 2000):
                with self.subTest(odd=odd, width=width):
                    self.assertEqual(make_sheet.wrap(measure, odd, font, width), make_sheet.wrap(measure, spaced, font, width))
        a = self.picture("a.png", (300, 100), "red")
        sheets = []
        for label in (spaced, "Paywall\tsigned out\ndark theme on a small phone"):
            out = self.dir / f"sheet{len(sheets)}.png"
            result = run("--out", str(out), "--height", "100", f"{label}={a}")
            self.assertEqual(result.returncode, 0, result.stderr)
            sheets.append(list(opened(out).convert("RGB").getdata()))
        self.assertEqual(sheets[0], sheets[1])

if __name__ == "__main__":
    unittest.main()
