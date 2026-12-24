"""Draw a map in the lantern look from real coastlines, as picture files for a brief's `Image`.

    uv run python tools/maps/storybook_map.py tools/maps/coffee-route.toml videos/<id>/input

It saves one picture for each place of the settings file (coffee-route-1.png, -2.png ...). Each
shows one place more, so short scenes with a hard cut between them make the route grow.

This is not part of the engine: the engine only gets the finished picture (README 130).
The land and the Nile come from Natural Earth (public domain). No borders and no words are drawn:
the names on screen are the engine's own labels.
All sizes below are in pixels of a 1080 x 1920 picture. It is drawn 3 times as large and saved
2 times as large, so the edges are smooth and a camera zoom stays sharp.
"""

import json
import math
import sys
import tomllib
from collections.abc import Callable
from itertools import pairwise
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

WIDTH, HEIGHT = 1080, 1920
DRAWN = 3
SAVED = 2
DATA = Path(__file__).parent / "data"

SEA = "#1d5c5c"
SEA_NEAR_LAND = "#3f8580"
WAVE = "#4d918b"
LAND = "#efb768"
LAND_LIGHT = "#f8d08a"
LAND_DARK = "#d98f4a"
SAGE = "#a9ad72"
LAND_SIDE = "#a4502c"
CREAM = "#fbe6bb"
GOLD = "#ffd56a"
TERRACOTTA = "#c2562f"
DEEP_RED = "#8a3420"
TEAL = "#1f6460"
TEAL_DARK = "#123f42"
BROWN = "#5a2c1b"

Point = tuple[float, float]


class Paper:
    """A picture to draw on, in pixels of the 1080 x 1920 frame."""

    def __init__(self, image: Image.Image) -> None:
        self.image = image
        self.pen = ImageDraw.Draw(image)

    def shape(self, points: list[Point], colour: str) -> None:
        self.pen.polygon([(x * DRAWN, y * DRAWN) for x, y in points], fill=colour)

    def oval(self, x: float, y: float, across: float, down: float, colour: str) -> None:
        """An oval with its middle at x, y."""
        box = [(x - across) * DRAWN, (y - down) * DRAWN, (x + across) * DRAWN, (y + down) * DRAWN]
        self.pen.ellipse(box, fill=colour)

    def box(self, left: float, top: float, right: float, bottom: float, colour: str) -> None:
        self.pen.rectangle([v * DRAWN for v in (left, top, right, bottom)], fill=colour)

    def line(self, points: list[Point], colour: str, width: float) -> None:
        big = [(x * DRAWN, y * DRAWN) for x, y in points]
        self.pen.line(big, fill=colour, width=round(width * DRAWN), joint="curve")
        for x, y in (points[0], points[-1]):
            self.oval(x, y, width / 2, width / 2, colour)


def empty_mask() -> Image.Image:
    return Image.new("L", (WIDTH * DRAWN, HEIGHT * DRAWN), 0)


def soften(mask: Image.Image, pixels: float) -> Image.Image:
    """Blur a mask. It is blurred small and enlarged again, which looks the same and is quick."""
    small = mask.resize((WIDTH // 2, HEIGHT // 2), Image.Resampling.BILINEAR)
    return small.filter(ImageFilter.GaussianBlur(pixels / 2)).resize(
        mask.size, Image.Resampling.BICUBIC
    )


def moved(mask: Image.Image, right: float, down: float) -> Image.Image:
    """The mask moved over; the strip it leaves behind at the edge stays as it was."""
    result = mask.copy()
    result.paste(mask, (round(right * DRAWN), round(down * DRAWN)))
    return result


def tint(image: Image.Image, colour: str, mask: Image.Image, strength: float = 1.0) -> None:
    """Lay a colour over the picture where the mask is white."""
    image.paste(Image.new("RGB", image.size, colour), mask=mask.point(lambda v: v * strength))


def mercator(north: float) -> float:
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(north) / 2)))


def placer(view: dict) -> Callable[[list[float]], Point]:
    """A function that turns [east, north] into a place in the picture."""
    east_0, north_0 = view["centre"]
    x_0, y_0 = view["centre_at"]
    size = view["pixels_per_degree"]

    def place(at: list[float]) -> Point:
        east, north = at
        return x_0 + (east - east_0) * size, y_0 - (mercator(north) - mercator(north_0)) * size

    return place


def land_mask(place: Callable[[list[float]], Point]) -> Image.Image:
    mask = empty_mask()
    pen = ImageDraw.Draw(mask)
    for outline, *lakes in json.loads((DATA / "land.json").read_text()):
        # Mercator has no poles, so the far south is left out.
        if min(north for _, north in outline) < -80:
            continue
        for ring, shade in [(outline, 255), *((lake, 0) for lake in lakes)]:
            points = [place(at) for at in ring]
            pen.polygon([(x * DRAWN, y * DRAWN) for x, y in points], fill=shade)
    # Rounder coasts, like the paintings: tiny bays and rocks disappear.
    return soften(mask, 5).point(lambda v: 255 if v > 127 else 0)


def smooth_curve(points: list[Point], steps: int = 24) -> list[Point]:
    """A soft curve through all the points (Catmull-Rom)."""
    padded = [points[0], *points, points[-1]]
    curve: list[Point] = []
    for i in range(len(points) - 1):
        a, b, c, d = padded[i : i + 4]
        for step in range(steps):
            t = step / steps
            curve.append(
                tuple(
                    0.5
                    * (
                        2 * b[k]
                        + (c[k] - a[k]) * t
                        + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t**2
                        + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t**3
                    )
                    for k in (0, 1)
                )  # type: ignore[arg-type]
            )
    return [*curve, points[-1]]


def dashes(curve: list[Point], dash: float, gap: float) -> list[list[Point]]:
    """Cut a curve into dashes of equal length."""
    pieces: list[list[Point]] = [[]]
    travelled = 0.0
    for before, after in pairwise(curve):
        length = math.dist(before, after)
        parts = max(1, round(length / 2))
        for part in range(parts):
            t = part / parts
            point = (
                before[0] + (after[0] - before[0]) * t,
                before[1] + (after[1] - before[1]) * t,
            )
            if (travelled + length * t) % (dash + gap) < dash:
                pieces[-1].append(point)
            elif pieces[-1]:
                pieces.append([])
        travelled += length
    return [piece for piece in pieces if len(piece) > 1]


def draw_sea_and_land(place: Callable[[list[float]], Point]) -> Image.Image:
    image = Image.new("RGB", (WIDTH * DRAWN, HEIGHT * DRAWN), SEA)
    land = land_mask(place)
    tint(image, SEA_NEAR_LAND, soften(land, 26), 0.9)
    wave_mask = Paper(empty_mask())
    for row in range(0, HEIGHT, 46):
        for column in range(0, WIDTH, 120):
            x = column + (row * 37) % 120
            y = row + (column * 13) % 21
            crest = [(x + i * 4, y - 5 * math.sin(i / 10 * math.pi)) for i in range(11)]
            wave_mask.line(crest, "#ffffff", 3)
    tint(image, WAVE, wave_mask.image, 0.6)
    # The land stands above the sea: a soft shadow, a terracotta side, then the top.
    tint(image, "#0c3034", soften(moved(land, 14, 26), 14), 0.75)
    for down in range(1, 13):
        tint(image, LAND_SIDE, moved(land, 0, down))
    tint(image, LAND, land)
    # Greener towards the north, sand in the south.
    north = Image.linear_gradient("L").resize(land.size).point(lambda v: max(0, 150 - v * 1.35))
    tint(image, SAGE, ImageChops.multiply(land, north), 0.9)
    # Two flat tones on top: a light rim along the upper coast and soft dunes inland.
    rim = ImageChops.subtract(land, moved(land, 0, 7))
    tint(image, LAND_LIGHT, rim)
    dunes = Paper(empty_mask())
    for row in range(0, HEIGHT + 90, 92):
        for column in range(-60, WIDTH, 210):
            x = column + (row * 71) % 210
            y = row + (column * 29) % 47
            top = [(x + i * 11, y - 17 * math.sin(i / 12 * math.pi)) for i in range(13)]
            under = [(x + i * 11, y - 5 * math.sin(i / 12 * math.pi)) for i in range(12, -1, -1)]
            dunes.shape([*top, *under], "#ffffff")
    inland = soften(land, 20).point(lambda v: 255 if v > 235 else 0)
    tint(image, LAND_DARK, ImageChops.multiply(dunes.image, inland), 0.42)
    return image


def draw_river(paper: Paper, place: Callable[[list[float]], Point]) -> None:
    for piece in json.loads((DATA / "rivers.json").read_text())["Nile"]:
        paper.line([place(at) for at in piece], SEA_NEAR_LAND, 7)


def draw_route(image: Image.Image, points: list[Point]) -> None:
    curve = smooth_curve(points)
    band = Paper(empty_mask())
    band.line(curve, "#ffffff", 34)
    tint(image, GOLD, soften(band.image, 14), 0.4)
    paper = Paper(image)
    dots = [dot for piece in dashes(curve, 30, 20) for dot in piece]
    for x, y in dots:
        paper.oval(x + 2, y + 5, 8.5, 8.5, DEEP_RED)
    for x, y in dots:
        paper.oval(x, y, 7, 7, CREAM)


def draw_glow(image: Image.Image, at: Point, size: float) -> None:
    glow = Paper(empty_mask())
    glow.oval(*at, size, size * 0.8, "#ffffff")
    tint(image, "#ffe7a0", soften(glow.image, size * 0.55), 0.85)


def draw_ring(paper: Paper, at: Point) -> None:
    """The lit mark on the true place."""
    x, y = at
    paper.oval(x + 2, y + 5, 27, 22, DEEP_RED)
    for size, colour in ((26, CREAM), (18, TERRACOTTA), (9, GOLD)):
        paper.oval(x, y, size, size * 0.82, colour)


def draw_shadow(image: Image.Image, at: Point, across: float) -> None:
    x, y = at
    shadow = Paper(empty_mask())
    shadow.oval(x + across * 0.35, y + 6, across * 1.15, across * 0.22, "#ffffff")
    tint(image, "#7a3a1e", soften(shadow.image, 8), 0.65)


def arc(x: float, y: float, across: float, up: float) -> list[Point]:
    """The top half of an oval, from left to right."""
    return [
        (x - across * math.cos(i / 24 * math.pi), y - up * math.sin(i / 24 * math.pi))
        for i in range(25)
    ]


def draw_domes(paper: Paper, x: float, y: float) -> None:
    """Old Istanbul: one great dome, two smaller ones and two slim towers."""
    for side in (-1, 1):
        tower = x + side * 92
        paper.box(tower - 8, y - 116, tower + 8, y, CREAM)
        paper.box(tower + 2, y - 116, tower + 8, y, LAND_DARK)
        paper.box(tower - 13, y - 88, tower + 13, y - 80, TERRACOTTA)
        paper.shape([(tower - 11, y - 116), (tower, y - 154), (tower + 11, y - 116)], TEAL)
    paper.box(x - 74, y - 48, x + 74, y, CREAM)
    paper.box(x + 24, y - 48, x + 74, y, "#eebf80")
    for side in (-1, 1):
        paper.shape(arc(x + side * 50, y - 46, 29, 32), TEAL)
    paper.box(x - 42, y - 74, x + 42, y - 40, CREAM)
    paper.shape(arc(x, y - 72, 46, 56), TEAL)
    paper.shape([*arc(x - 10, y - 74, 24, 42), (x - 10, y - 74)], "#3a8880")
    paper.line([(x, y - 128), (x, y - 146)], GOLD, 5)
    for door in (-46, 0, 46):
        paper.shape([*arc(x + door, y - 18, 11, 15), (x + door + 11, y), (x + door - 11, y)], GOLD)


def draw_pyramids(paper: Paper, x: float, y: float) -> None:
    for left, size in ((x + 40, 62), (x - 28, 92)):
        top = (left, y - size)
        paper.shape([(left - size * 0.8, y), top, (left + size * 0.8, y)], CREAM)
        paper.shape([(left + size * 0.12, y), top, (left + size * 0.8, y)], TERRACOTTA)
        for step in (0.3, 0.55, 0.78):
            wide = size * 0.8 * step
            level = y - size * (1 - step)
            edge = left + size * 0.12 * step
            paper.line([(left - wide + 3, level), (edge, level)], "#e2b06c", 2)


def draw_coffee(paper: Paper, x: float, y: float) -> None:
    """A coffee branch with red cherries behind an open sack of roasted beans."""
    stem = [(x + 20, y - 40), (x + 42, y - 96), (x + 82, y - 140)]
    paper.line(smooth_curve(stem), BROWN, 7)
    leaves = ((22, -112, 2.5), (74, -88, 0.35), (58, -150, 2.1), (112, -140, 0.2))
    for leaf_right, leaf_down, turn in leaves:
        leaf_x, leaf_y = x + leaf_right, y + leaf_down
        along = (math.cos(turn), -math.sin(turn))
        side = (-along[1], along[0])
        edge = [
            (
                leaf_x + along[0] * 38 * math.cos(a) + side[0] * 15 * math.sin(a),
                leaf_y + along[1] * 38 * math.cos(a) + side[1] * 15 * math.sin(a),
            )
            for a in (i / 20 * 2 * math.pi for i in range(20))
        ]
        paper.shape(edge, TEAL)
        paper.shape(edge[:11], "#357f6c")
    for cherry_x, cherry_y in ((48, -104), (66, -116), (56, -84), (84, -126)):
        paper.oval(x + cherry_x, y + cherry_y, 12, 12, "#c8301f")
        paper.oval(x + cherry_x - 4, y + cherry_y - 4, 4, 4, "#f2876a")
    side = [(x + 40, y), (x + 54, y - 22), (x + 40, y - 62)]
    paper.shape([(x - 58, y - 62), (x - 72, y - 22), (x - 60, y), *side], "#d9a05b")
    paper.shape([(x + 8, y - 62), (x + 20, y), *side], "#b97a3e")
    paper.oval(x - 9, y - 64, 56, 20, "#f0c684")
    paper.oval(x - 9, y - 66, 45, 15, BROWN)
    for bean_x, bean_y in (
        (-38, -70),
        (-20, -76),
        (0, -74),
        (18, -70),
        (-28, -62),
        (-8, -64),
        (10, -61),
    ):
        paper.oval(x + bean_x, y + bean_y, 11, 8, "#7d4226")
        paper.line([(x + bean_x - 6, y + bean_y + 1), (x + bean_x + 6, y + bean_y - 1)], BROWN, 2)


def draw_boat(paper: Paper, x: float, y: float) -> None:
    paper.line([(x, y - 14), (x, y - 88)], BROWN, 5)
    paper.shape([(x + 5, y - 88), (x + 50, y - 26), (x + 5, y - 22)], CREAM)
    paper.shape([(x - 5, y - 78), (x - 40, y - 26), (x - 5, y - 22)], "#f0c684")
    paper.shape([(x - 54, y - 18), (x + 58, y - 18), (x + 38, y + 8), (x - 36, y + 8)], TERRACOTTA)
    paper.shape([(x - 54, y - 18), (x + 58, y - 18), (x + 54, y - 11), (x - 48, y - 11)], GOLD)


SIGNS = {
    "domes": (draw_domes, 100),
    "pyramids": (draw_pyramids, 88),
    "coffee": (draw_coffee, 70),
    "boat": (draw_boat, 0),
}


def light_and_grain(image: Image.Image, grain: Image.Image) -> Image.Image:
    """Warm light in the middle, darker near the edges, and a fine grain like the paintings."""
    ring = Image.radial_gradient("L").resize(image.size, Image.Resampling.BICUBIC)
    tint(image, "#3a1a10", ring.point(lambda v: max(0, v - 120) * 1.5), 0.6)
    tint(image, "#ffcf7a", ImageChops.invert(ring).point(lambda v: max(0, v - 110)), 0.22)
    return ImageChops.overlay(image, grain)


def draw_places(
    image: Image.Image,
    place: Callable[[list[float]], Point],
    places: list[dict],
    extras: list[dict],
) -> None:
    """The lit places, the way between them, and the signs."""
    for item in places:
        draw_glow(image, place(item["at"]), 62)
    way = [at for item in places for at in [*item.get("way", []), item["at"]]]
    if len(way) > 1:
        draw_route(image, [place(at) for at in way])
    paper = Paper(image)
    for item in places:
        draw_ring(paper, place(item["at"]))
    # The furthest north is drawn first, so a nearer sign stands in front of it.
    for item in sorted([*places, *extras], key=lambda i: -i["sign_at"][1]):
        draw_sign, across = SIGNS[item["sign"]]
        at = place(item["sign_at"])
        if across:
            draw_shadow(image, at, across)
        draw_sign(paper, *at)


def draw_maps(settings: dict) -> list[Image.Image]:
    """One picture for each place; they differ only in the places and the way."""
    place = placer(settings["view"])
    ground = draw_sea_and_land(place)
    draw_river(Paper(ground), place)
    saved_size = (WIDTH * SAVED, HEIGHT * SAVED)
    grain = Image.effect_noise(saved_size, 10).convert("RGB")
    pictures: list[Image.Image] = []
    for shown in range(1, len(settings["places"]) + 1):
        image = ground.copy()
        draw_places(image, place, settings["places"][:shown], settings.get("extras", []))
        small = image.resize(saved_size, Image.Resampling.LANCZOS)
        pictures.append(light_and_grain(small, grain))
    return pictures


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit("Usage: storybook_map.py <map settings .toml> <folder for the pictures>")
    settings_file, folder = Path(sys.argv[1]), Path(sys.argv[2])
    folder.mkdir(parents=True, exist_ok=True)
    pictures = draw_maps(tomllib.loads(settings_file.read_text()))
    for number, picture in enumerate(pictures, start=1):
        picture_file = folder / f"{settings_file.stem}-{number}.png"
        picture.save(picture_file)
        print(f"Saved {picture_file}")


if __name__ == "__main__":
    main()
