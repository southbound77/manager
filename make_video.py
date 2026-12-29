"""Makes one vertical video: plain white text that doesn't move, on black or over one of your clips.

  python make_video.py out.mp4      today's line from content.json
  python make_video.py out.mp4 3    line number 3 (counting from 0)
"""
import datetime
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).parent
W, H, FPS = 1080, 1920, 30
MAX_W = 800  # keeps the text clear of TikTok's buttons on the right


def pick(items, today=None):
    today = today or (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=6)).date()
    return today.toordinal() % len(items)


def wrap(text, font):
    """Splits text into the fewest lines that fit, with the lines about the same length."""
    def lines_for(limit):
        lines = [""]
        for word in text.split():
            longer = f"{lines[-1]} {word}".strip()
            if font.getlength(longer) <= limit or not lines[-1]:
                lines[-1] = longer
            else:
                lines.append(word)
        return lines
    best = lines_for(MAX_W)
    for limit in range(MAX_W, 200, -20):
        tighter = lines_for(limit)
        if len(tighter) > len(best):
            break
        if max(map(font.getlength, tighter)) <= limit:
            best = tighter
    return best


def draw_text(text, small):
    im = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(im)
    big = ImageFont.truetype(str(HERE / "assets" / "Inter.ttf"), 76)
    little = ImageFont.truetype(str(HERE / "assets" / "Inter.ttf"), 44)
    lines = wrap(text, big)
    y = 860 - len(lines) * 94 / 2
    for line in lines:
        d.text((W / 2, y), line, font=big, fill="white", anchor="ma", stroke_width=4, stroke_fill="black")
        y += 94
    d.text((W / 2, y + 40), small, font=little, fill="white", anchor="ma", stroke_width=3, stroke_fill="black")
    return im


def make(out, content, index=None):
    settings = content["videos"]
    items = settings["items"]
    index = pick(items) if index is None else index % len(items)
    clips = sorted(p for p in (HERE / "clips").glob("*") if p.suffix.lower() in (".mp4", ".mov", ".webm", ".mkv"))
    seconds = str(settings["seconds"])
    with tempfile.TemporaryDirectory() as tmp:
        png = Path(tmp) / "text.png"
        draw_text(items[index]["text"], settings["small_text"]).save(png)
        if clips:
            back = ["-stream_loop", "-1", "-i", str(clips[index % len(clips)])]
        else:
            back = ["-f", "lavfi", "-i", f"color=black:s={W}x{H}:r={FPS}"]
        part = Path(out).with_name("part-" + Path(out).name)
        # Discord's free upload limit is 10 MB, so the bitrate is capped to stay under it.
        done = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *back, "-i", str(png), "-filter_complex",
            f"[0:v]fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1[b];"
            "[b][1:v]overlay,format=yuv420p[v]", "-map", "[v]", "-t", seconds, "-an", "-c:v", "libx264",
            "-preset", "medium", "-crf", "20", "-maxrate", "7M", "-bufsize", "8M", "-movflags", "+faststart", str(part)])
    if done.returncode:
        sys.exit("ffmpeg couldn't make the video. If you just added a clip, try taking it out.")
    part.replace(out)
    return items[index]


if __name__ == "__main__":
    data = json.loads((HERE / "content.json").read_text(encoding="utf-8"))
    print(make(sys.argv[1], data, int(sys.argv[2]) if len(sys.argv) > 2 else None)["text"])
