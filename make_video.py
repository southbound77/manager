"""Makes one vertical promo video: torn paper strips with a line of text, then an end card.

  python make_video.py out.mp4            today's line from content.json
  python make_video.py out.mp4 3          line number 3 (counting from 0)
  python make_video.py out.mp4 3 --still  only save a few frames as PNGs, to check the look

If the clips folder has any videos in it, one plays behind the text in black and white.
"""
import datetime
import json
import math
import random
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

HERE = Path(__file__).parent
W, H = 1080, 1920
FPS, HOLD = 30, 4          # a new drawing every 4 frames gives it the stop-motion look
STEPS_PER_SEC = FPS / HOLD
LEFT, RIGHT = 70, 930      # TikTok's buttons cover the right edge
PAPER, INK = (232, 230, 225), (17, 17, 17)


def pick(items, today=None):
    today = today or (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=6)).date()
    return today.toordinal() % len(items)


def strip(text, font_name, size, seed, inverted=False, max_w=RIGHT - LEFT):
    """One line of text on a torn piece of paper, slightly crooked."""
    rnd = random.Random(seed)
    pad_x, pad_y = 34, 20
    while True:
        font = ImageFont.truetype(str(HERE / "assets" / font_name), size)
        box = font.getbbox(text)
        if box[2] - box[0] + pad_x * 2 + 20 <= max_w or size < 40:
            break
        size -= 4
    asc, desc = font.getmetrics()
    top, bottom = font.getbbox("hlkd")[1], font.getbbox("pgyq")[3]
    w, h = box[2] - box[0] + pad_x * 2, bottom - top + pad_y * 2
    im = Image.new("RGBA", (w + 20, h + 20))
    edge = []
    for x in range(0, w + 1, 14):
        edge.append((10 + x, 10 + rnd.gauss(0, 2.4)))
    for y in range(0, h + 1, 12):
        edge.append((10 + w + rnd.gauss(0, 4), 10 + y))
    for x in range(w, -1, -14):
        edge.append((10 + x, 10 + h + rnd.gauss(0, 2.4)))
    for y in range(h, -1, -12):
        edge.append((10 + rnd.gauss(0, 4), 10 + y))
    paper, ink = (INK, PAPER) if inverted else (PAPER, INK)
    d = ImageDraw.Draw(im)
    d.polygon(edge, fill=paper + (255,), outline=(PAPER if inverted else (150, 148, 143)) + (255,))
    d.text((10 + pad_x - box[0], 10 + pad_y - top), text, font=font, fill=ink + (255,))
    for _ in range(int(w * h / 900)):           # specks, so it looks photocopied
        x, y, r = rnd.uniform(14, w), rnd.uniform(14, h), rnd.choice([0.5, 0.5, 1, 1.5])
        d.ellipse((x - r, y - r, x + r, y + r), fill=rnd.choice([paper, ink]) + (255,))
    return im.rotate(rnd.uniform(-2.2, 2.2), expand=True, resample=Image.BICUBIC)


def paste(frame, im, x, y, shadow=True):
    x, y = int(x), int(y)
    if shadow:
        dark = Image.new("RGBA", im.size, (0, 0, 0, 255))
        dark.putalpha(im.getchannel("A").point(lambda v: v * 0.75))
        frame.alpha_composite(dark, (max(0, x - 9), y + 11))
    frame.alpha_composite(im, (max(0, x), y))


def layout(lines, seed):
    rnd = random.Random(seed)
    invert_at = rnd.randrange(len(lines)) if len(lines) > 1 else -1
    size = {1: 210, 2: 200, 3: 180, 4: 160}.get(len(lines), 140)
    strips = [strip(t, "Anton.ttf", size, seed * 31 + i, i == invert_at) for i, t in enumerate(lines)]
    gap = 6
    y = 800 - (sum(s.height for s in strips) + gap * (len(strips) - 1)) / 2
    out = []
    for i, s in enumerate(strips):
        room = RIGHT - LEFT - s.width
        out.append((s, LEFT + max(0, room) * (0.12 + 0.5 * rnd.random()), y))
        y += s.height + gap
    return out


def frames(lines, end_lines, seed, has_clip):
    """Yields RGBA drawings, STEPS_PER_SEC of them per second."""
    bgs = [Image.open(HERE / "assets" / f"bg{i}.jpg").convert("RGBA") for i in (1, 2, 3)]
    vx = Image.open(HERE / "assets" / "vx.png").convert("RGBA")
    rnd = random.Random(seed)
    placed = layout(lines, seed)
    every = 3                                   # drawings between one strip and the next
    first = 1
    read = max(16, 7 + 3 * sum(len(t.split()) for t in lines))
    part1 = first + every * (len(lines) - 1) + read
    # The typewriter font's 1 looks like an l, so any line with a 1 in it uses the other font.
    end = [strip(t, "Anton.ttf" if "1" in t else "SpecialElite.ttf", s, seed * 77 + i)
           for i, (t, s) in enumerate(end_lines)]
    part2 = 24

    for n in range(part1 + part2):
        bg = bgs[(n // 3 + seed) % 3]
        if (n // 3) % 2:
            bg = ImageOps.mirror(bg)
        if has_clip:
            frame = Image.new("RGBA", (W, H), (0, 0, 0, 90 if n < part1 else 190))
        else:
            frame = bg.copy()
        jx = lambda a: rnd.uniform(-a, a)
        if n < part1:
            for i, (s, x, y) in enumerate(placed):
                age = n - first - i * every
                if age < 0:
                    continue
                if age == 0:                    # lands a bit too big, then settles
                    s = s.resize((int(s.width * 1.06), int(s.height * 1.06)), Image.BICUBIC)
                    x, y = x - s.width * 0.03, y - s.height * 0.03
                paste(frame, s, x + jx(1.6), y + jx(1.6))
        else:
            k = n - part1
            big = vx if k else vx.resize((int(vx.width * 1.08), int(vx.height * 1.08)), Image.BICUBIC)
            paste(frame, big, (W - big.width) / 2 + jx(2), 690 - big.height / 2 + jx(2), shadow=False)
            y = 1000
            for i, s in enumerate(end):
                if k >= 3 + i * 3:
                    paste(frame, s, (LEFT + RIGHT - s.width) / 2 + jx(1.5), y + jx(1.5))
                y += s.height + 4
        yield frame


def make(out, content, index=None, stills=False):
    items = content["videos"]["items"]
    index = pick(items) if index is None else index % len(items)
    item = items[index]
    lines = item["text"].split("|")
    end_lines = [(t, s) for t, s in zip(content["videos"]["end_card"], (84, 72, 72))]
    clips = sorted(p for p in (HERE / "clips").glob("*") if p.suffix.lower() in (".mp4", ".mov", ".webm", ".mkv"))
    clip = clips[index % len(clips)] if clips else None
    drawings = frames(lines, end_lines, index + 1, bool(clip))

    if stills:
        drawings = list(drawings)
        for n in (1, 5, len(drawings) - 26, len(drawings) - 1):
            drawings[n].convert("RGB").save(f"{Path(out).with_suffix('')}-{n:03d}.png")
        return item

    tmp = Path(out).with_name("part-" + Path(out).name)
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    pipe = ["-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(STEPS_PER_SEC), "-i", "-"]
    if clip:
        cmd += ["-stream_loop", "-1", "-i", str(clip)] + pipe + ["-filter_complex",
            f"[0:v]fps={FPS},scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
            f"hue=s=0,eq=contrast=1.25:brightness=-0.04[c];[1:v]fps={FPS}[t];"
            "[c][t]overlay=shortest=1,format=yuv420p[v]", "-map", "[v]"]
    else:
        cmd += pipe + ["-vf", f"fps={FPS},format=yuv420p"]
    # Discord's free upload limit is 10 MB, so the bitrate is capped to stay under it.
    cmd += ["-an", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "6M", "-bufsize", "8M",
            "-movflags", "+faststart", str(tmp)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for frame in drawings:
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
    except BrokenPipeError:
        pass
    if proc.wait():
        sys.exit("ffmpeg couldn't make the video. If you just added a clip, try taking it out.")
    tmp.replace(out)
    return item


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    data = json.loads((HERE / "content.json").read_text(encoding="utf-8"))
    made = make(args[0], data, int(args[1]) if len(args) > 1 else None, "--still" in sys.argv)
    print(made["text"].replace("|", " "))
