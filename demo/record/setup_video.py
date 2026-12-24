"""Build demo/setup.mp4 and two short GIFs from still pictures and setup_scenes.yml.

    python demo/record/setup_video.py --hide <folder with the original pictures>   # once: writes setup/*.png
    python demo/record/setup_video.py                                              # the video

The originals show addresses and keys, so they are never committed. --hide removes everything
private from a copy (text is painted over first, then blurred), and only those copies are kept.
Needs ffmpeg, Pillow and PyYAML.
"""

import argparse
import re
import subprocess
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).parent
DEMO, SHOTS = HERE.parent, HERE / "setup"
FPS, SIZE, STAGE = 30, (1280, 720), (1280, 608)
INK, PAPER, MUTED, ACCENT = "#0f1222", "#ffffff", "#aab2d5", "#ff9f1c"
MOVE, READ_PER_WORD = 0.8, 0.27


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    style = "Bold" if bold else "Regular"
    path = subprocess.run(["fc-match", "-f", "%{file}", f"sans:style={style}"], capture_output=True, text=True).stdout
    return ImageFont.truetype(path, size)


def wipe(image: Image.Image, box: tuple) -> None:
    """Paint over the box with its background, add plain bars, and blur: nothing original is left."""
    x0, y0, x1, y1 = box
    part = image.crop(box)
    colours = part.quantize(8).convert("RGB").getcolors(part.width * part.height)
    back = max(colours)[1]
    clean = Image.new("RGB", part.size, back)
    draw = ImageDraw.Draw(clean)
    bar = tuple(min(255, c + 70) if sum(back) < 380 else max(0, c - 70) for c in back)
    for y in range(8, max(9, part.height - 6), 22):
        draw.rounded_rectangle((8, y, part.width * 0.8, y + 9), 4, fill=bar)
    image.paste(clean.filter(ImageFilter.GaussianBlur(5)), (x0, y0))


def hide(originals: Path, scenes: list[dict]) -> None:
    SHOTS.mkdir(exist_ok=True)
    files = {int(re.search(r"-(\d+)\.jpg$", f.name)[1]): f for f in originals.glob("*.jpg")}
    for number, scene in enumerate(scenes):
        if "shot" not in scene:
            continue
        image = Image.open(files[scene["shot"]]).convert("RGB")
        if "keep" in scene:
            shown = Image.new("RGB", image.size, "#0b0b12")
            for box in scene["keep"]:
                shown.paste(image.crop(box), box[:2])
            image = shown
        elif scene["shot"] < 37 and not scene.get("panel"):  # Google Cloud: the account picture at the top right
            wipe(image, (1450, 0, image.width, 84))
        for box in scene.get("hide", []):
            wipe(image, tuple(box))
        image.quantize(256, dither=Image.Dither.NONE).save(SHOTS / f"{number:02}.png", optimize=True)


def fit(box: list, image: Image.Image) -> tuple:
    """The box with the stage's proportions, inside the picture."""
    x0, y0, x1, y1 = box
    ratio = STAGE[0] / STAGE[1]
    width = min(max(x1 - x0, (y1 - y0) * ratio), image.width, image.height * ratio)
    height = width / ratio
    x = min(max((x0 + x1 - width) / 2, 0), image.width - width)
    y = min(max((y0 + y1 - height) / 2, 0), image.height - height)
    return x, y, x + width, y + height


def frame(image: Image.Image, view: tuple, bar: Image.Image, mark: list | None = None) -> Image.Image:
    out = Image.new("RGB", SIZE, INK)
    out.paste(image.resize(STAGE, Image.Resampling.BICUBIC, box=view), (0, 0))
    if mark:
        scale = STAGE[0] / (view[2] - view[0])
        x0, y0, x1, y1 = [(v - view[i % 2]) * scale for i, v in enumerate(mark)]
        ImageDraw.Draw(out).rounded_rectangle((x0 - 5, y0 - 5, x1 + 5, y1 + 5), 10, outline=ACCENT, width=5)
    out.paste(bar, (0, STAGE[1]))
    return out


def wrapped(draw, text: str, face, width: int) -> list[str]:
    lines = [""]
    for word in text.split():
        longer = f"{lines[-1]} {word}".strip()
        lines = [*lines[:-1], longer] if draw.textlength(longer, font=face) <= width else [*lines, word]
    return lines


def caption(text: str, step: int, steps: int) -> Image.Image:
    bar = Image.new("RGB", (SIZE[0], SIZE[1] - STAGE[1]), INK)
    draw = ImageDraw.Draw(bar)
    draw.rectangle((0, 0, SIZE[0] * step / steps, 5), fill=ACCENT)
    face = font(30, bold=True)
    lines = wrapped(draw, text, face, SIZE[0] - 90)
    for i, line in enumerate(lines):
        draw.text((45, 60 + (i - (len(lines) - 1) / 2) * 40), line, font=face, fill=PAPER, anchor="lm")
    return bar


def card(title: str, text: str = "") -> Image.Image:
    out = Image.new("RGB", SIZE, INK)
    draw = ImageDraw.Draw(out)
    draw.text((640, 325 if text else 360), title, font=font(50, bold=True), fill=PAPER, anchor="mm")
    draw.text((640, 400), text, font=font(28), fill=MUTED, anchor="mm")
    return out


def frames(scenes: list[dict]):
    """(frame, how many times to show it), and the second each section starts."""
    steps = sum("shot" in s for s in scenes)
    step = 0
    for number, scene in enumerate(scenes):
        if "shot" not in scene:
            title, text = scene.get("card") or (scene["section"], "")
            yield number, card(title, text), int(FPS * (1.8 if "section" in scene else 4))
            continue
        step += 1
        image = Image.open(SHOTS / f"{number:02}.png").convert("RGB")
        bar = caption(scene["text"], step, steps)
        start, end = fit([0, 0, *image.size], image), fit(scene["zoom"], image)
        yield number, frame(image, start, bar), int(FPS * 0.6)
        count = int(FPS * MOVE)
        for i in range(1, count + 1):
            t = i / count
            t = t * t * (3 - 2 * t)
            yield number, frame(image, tuple(a + (b - a) * t for a, b in zip(start, end, strict=True)), bar), 1
        yield number, frame(image, end, bar, scene.get("mark")), int(FPS * max(2.2, READ_PER_WORD * len(scene["text"].split())))


def ffmpeg(*args, **kwargs):
    return subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True, **kwargs)


def build(scenes: list[dict]) -> None:
    mp4 = DEMO / "setup.mp4"
    encoder = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % SIZE, "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(mp4)],
        stdin=subprocess.PIPE)
    shown, starts = 0, []
    sections = [i for i, s in enumerate(scenes) if "section" in s]
    for number, picture, times in frames(scenes):
        if number in sections[len(starts):]:
            starts.append(shown / FPS)
        data = picture.tobytes()
        for _ in range(times):
            encoder.stdin.write(data)
        shown += times
    encoder.stdin.close()
    if encoder.wait():
        raise SystemExit("ffmpeg failed")
    print(f"{mp4.name}: {mp4.stat().st_size / 1e6:.1f} MB, {shown / FPS:.0f} s")
    for name, start, end in zip(("google", "telegram"), starts, [*starts[1:], shown / FPS], strict=True):
        gif = DEMO / f"setup-{name}.gif"
        ffmpeg("-ss", start, "-t", end - start, "-i", mp4, "-vf",
               "fps=4,scale=720:-1:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff:max_colors=96[p];[b][p]paletteuse=dither=none:diff_mode=rectangle", gif)
        print(f"{gif.name}: {gif.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--hide", type=Path, metavar="FOLDER", help="make the clean pictures from the originals, and stop")
    args = parser.parse_args()
    plan = yaml.safe_load((HERE / "setup_scenes.yml").read_text())
    hide(args.hide, plan) if args.hide else build(plan)
