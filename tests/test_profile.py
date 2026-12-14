"""Offline regression tests for the checked-in GitHub profile."""
import contextlib
import io
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import gen_oss_svg
import gen_profile
import iso
import iso_scenes
import link_scenes

ASSETS = ROOT / "assets"
README = (ROOT / "README.md").read_text(encoding="utf-8")


class ProfileTests(unittest.TestCase):
    def test_code_only_art(self):
        # Reject external texture reads even if a script converts the result to paths.
        def reject(*args, **kwargs):
            self.fail(f"Unexpected file read while drawing the scenes: {args[0]}")

        with mock.patch("builtins.open", reject), mock.patch("io.open", reject):
            for draw in (iso_scenes.ps2cc, iso_scenes.shortcircuit, iso_scenes.realworn,
                         iso_scenes.realdust, iso_scenes.swayfield, iso_scenes.realindex):
                iso.check_svg(draw.__name__, draw())
            for name, svg in link_scenes.link_tiles().items():
                iso.check_svg(name, svg)
            iso.check_svg("oss.svg", gen_oss_svg.build(gen_oss_svg.SAMPLE))

    def test_forbidden_resources(self):
        for content in ('<image href="data:image/jpeg;base64,abc"/>', '<feImage href="tile.png"/>',
                        '<script/>', '<foreignObject/>', '<use href="example.svg#shape"/>',
                        '<style>path{fill:url(file.png)}</style>', '<use href="#missing"/>'):
            with self.subTest(content=content), self.assertRaises(ValueError):
                iso.check_svg("test", f"<svg>{content}</svg>")

    def test_profile_assets(self):
        paths = re.findall(r'<img src="assets/([^"]+)"', README)
        self.assertEqual(len(paths), 15)
        self.assertNotIn("card-stack.svg", paths)
        self.assertEqual(set(paths), {f.name for f in ASSETS.glob("*.svg")})
        for name in paths:
            with self.subTest(asset=name):
                text = (ASSETS / name).read_text(encoding="utf-8")
                iso.check_svg(name, text, kitchen=name == "hero.svg")
                self.assertIn("prefers-reduced-motion", text)
                self.assertIn("@keyframes", text)
                if name != "hero.svg":
                    self.assertNotIn("data:", text.lower())

    def test_rebuild_matches_assets(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(gen_profile, "OUT", Path(tmp)):
            with contextlib.redirect_stdout(io.StringIO()):
                gen_profile.main()
            for file in Path(tmp).glob("*.svg"):
                with self.subTest(asset=file.name):
                    # JPEG encoders can differ across platforms.
                    def read(path):
                        return re.sub(r"base64,[^\"]+", "base64,", path.read_text(encoding="utf-8"))
                    self.assertTrue(read(file) == read(ASSETS / file.name), f"Regenerate {file.name}")

    def test_foreground_survives_cyclic_depth_order(self):
        scene = iso.Scene(20, 0, 0)
        # Interlocking faces constrain A before B, B before C and C before A.
        # Resolving that cycle must never postpone them past a falling item.
        a = iso.Node((0, 0, 2, 2, 3, 3))
        b = iso.Node((1, 1, 1, 2, 2, 5))
        c = iso.Node((1, 2, 0, 2, 5, 2))
        parcel = iso.Node((1, 1, 0, 2, 2, 1), layer=2)
        for first, second in ((a, b), (b, c), (c, a)):
            self.assertEqual(scene._order([second, first]), [first, second])
        self.assertIs(scene._order([a, parcel, b, c])[-1], parcel)

    def test_billboard_padding(self):
        svg = ET.fromstring(gen_oss_svg.build(gen_oss_svg.SAMPLE))
        glass = svg.find(".//{*}mask[@id='clear-glass']")
        board = glass.findall("{*}rect")[-1]
        ticker = svg.find(".//{*}clipPath[@id='omq']/{*}rect")
        for axis, dimension in (("x", "width"), ("y", "height")):
            start = float(ticker.get(axis)) - float(board.get(axis))
            end = float(board.get(dimension)) - float(ticker.get(dimension)) - start
            self.assertGreaterEqual(min(start, end), 10)

    def test_navigation_and_roles(self):
        links = re.findall(r'<a href="([^"]+)"><img src="assets/btn-(\w+).svg"[^>]+/></a>', README)
        self.assertEqual([name for href, name in links], ["portfolio", "linkedin", "itch", "email"])
        self.assertEqual(links[0][0], "https://nabaskarbrahma.vercel.app/")
        self.assertEqual(len({href for href, name in links}), 4)
        hero = ET.parse(ASSETS / "hero.svg")
        labels = [el.text for el in hero.iterfind(".//{*}text")]
        for role in ("Technical Artist", "Game Programmer", "QA Tester", "3D Artist", "Creative Developer"):
            self.assertTrue(any(role in (label or "") for label in labels), role)
            self.assertIn(role, README)


if __name__ == "__main__":
    unittest.main()
