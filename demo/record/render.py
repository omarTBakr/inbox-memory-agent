"""Cut the waits out of the recording and write demo/walkthrough.mp4 and demo/walkthrough.gif. Needs ffmpeg."""

import json
import subprocess
from pathlib import Path

HERE = Path(__file__).parent
OUT, DEMO = HERE / "out", HERE.parent


def kept(duration: float, waits: list[dict]) -> list[tuple[float, float]]:
    """The parts of the recording outside the waits."""
    parts, cursor = [], 0.0
    for wait in sorted(waits, key=lambda w: w["start"]):
        if wait["start"] > cursor:
            parts.append((cursor, wait["start"]))
        cursor = max(cursor, wait["end"])
    return parts + ([(cursor, duration)] if duration > cursor else [])


def ffmpeg(*args) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


def main() -> None:
    timeline = json.loads((OUT / "timeline.json").read_text())
    parts = kept(timeline["duration"], timeline["segments"])
    cuts = [f"[0:v]trim={a}:{b},setpts=PTS-STARTPTS[v{i}]" for i, (a, b) in enumerate(parts)]
    joined = "".join(f"[v{i}]" for i in range(len(parts)))
    mp4, gif, palette = DEMO / "walkthrough.mp4", DEMO / "walkthrough.gif", OUT / "palette.png"
    ffmpeg("-i", OUT / "walkthrough.webm", "-filter_complex", ";".join([*cuts, f"{joined}concat=n={len(parts)}[out]"]),
           "-map", "[out]", "-r", 30, "-c:v", "libx264", "-crf", 23, "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4)
    scale = "fps=5,scale=800:-1:flags=lanczos"
    ffmpeg("-i", mp4, "-vf", f"{scale},palettegen=stats_mode=diff:max_colors=128", palette)
    ffmpeg("-i", mp4, "-i", palette, "-lavfi", f"{scale}[x];[x][1:v]paletteuse=dither=none:diff_mode=rectangle", gif)
    for file in (mp4, gif):
        print(f"{file.name}: {file.stat().st_size / 1e6:.1f} MB, {sum(b - a for a, b in parts):.0f} s")


if __name__ == "__main__":
    main()
