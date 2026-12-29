"""Runs VX Bot's posts for The PR1SVX Community.

  python manager.py video            make today's TikTok video and send it to the mod channel
  python manager.py songs            count what opted-in people are playing on Spotify right now
  python manager.py weekly           post today's challenge, poll, song or question
  python manager.py weekly monday    post a certain day's activity now

Needs the DISCORD_BOT_TOKEN environment variable (a GitHub secret). Edit content.json to change the words.
"""
import datetime
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import songs

API = "https://discord.com/api/v10"
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
WEEK_ZERO = datetime.date(2026, 12, 28)  # the Monday when the lists started from the top


def api(method, path, body=None, file=None):
    kind, data = "application/json", None if body is None else json.dumps(body).encode()
    if file:
        line = uuid.uuid4().hex
        kind = f"multipart/form-data; boundary={line}"
        data = (
            f'--{line}\r\nContent-Disposition: form-data; name="payload_json"\r\n'
            "Content-Type: application/json\r\n\r\n".encode() + data
            + f'\r\n--{line}\r\nContent-Disposition: form-data; name="files[0]"; filename="{Path(file).name}"\r\n'
              "Content-Type: video/mp4\r\n\r\n".encode() + Path(file).read_bytes()
            + f"\r\n--{line}--\r\n".encode()
        )
    for _ in range(6):
        req = urllib.request.Request(API + path, method=method, data=data, headers={
            "Authorization": "Bot " + os.environ["DISCORD_BOT_TOKEN"].strip(),
            "Content-Type": kind,
            "User-Agent": "DiscordBot (https://github.com/southbound77/manager, 1.0)",
        })
        try:
            with urllib.request.urlopen(req, timeout=120) as res:
                raw = res.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as err:
            text = err.read().decode(errors="replace")
            if err.code == 429:
                try:
                    wait = float(json.loads(text).get("retry_after", 5))
                except ValueError:
                    wait = 5
                time.sleep(wait + 0.5)
                continue
            hint = {
                401: "The bot token is wrong. Reset it on the bot's page and update the secret.",
                403: "VX Bot can't see or post in that channel. Check the channel's permissions.",
                413: "The video is too big for Discord.",
            }.get(err.code, "")
            sys.exit(f"Discord said no to {method} {path} ({err.code}): {text}\n{hint}")
    sys.exit("Discord kept rate limiting. Run it again in a few minutes.")


def server(content):
    match = content["server_name_contains"]
    guilds = [g for g in api("GET", "/users/@me/guilds") if match.lower() in g["name"].lower()]
    if len(guilds) != 1:
        sys.exit(f"VX Bot should be in exactly one server with '{match}' in its name, but it's in {len(guilds)}.")
    return guilds[0]["id"]


def channel(content, name):
    for c in api("GET", f"/guilds/{server(content)}/channels"):
        if c["name"].lower() == name.lower() and c["type"] in (0, 5):
            return c["id"]
    sys.exit(f"There's no #{name} channel in the server.")


def send(channel_id, body, file=None):
    return api("POST", f"/channels/{channel_id}/messages", {**body, "allowed_mentions": {"parse": []}}, file)


def today():
    # Minus 6 hours so it's the US Central date even when GitHub runs late.
    return (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(hours=6)).date()


def weekly_body(content, day, date):
    plan = content["weekly"].get(day)
    if not plan or not plan["items"]:
        return None, None
    week = (date - WEEK_ZERO).days // 7
    item = plan["items"][week % len(plan["items"])]
    if isinstance(item, dict):
        return plan["channel"], {"poll": {
            "question": {"text": item["question"]},
            "answers": [{"poll_media": {"text": a}} for a in item["answers"]],
            "duration": 96, "allow_multiselect": False,
        }}
    # First sentence big, anything after it in normal text, same as the welcome and rules cards.
    big, dot, rest = item.partition(". ")
    embeds = [{"color": songs.LIGHT, "description": f"-# {plan['title']}\n# {big}{dot.strip()}\n{rest}".strip()}]
    if plan.get("footer"):
        embeds.append({"color": songs.DARK, "description": plan["footer"]})
    return plan["channel"], {"embeds": embeds}


def weekly(content, day=None):
    day = (day or DAYS[today().weekday()]).lower()
    if day == "friday":
        songs.post(api, send, content)
        return
    name, body = weekly_body(content, day, today())
    if not body:
        print(f"Nothing to post for {day}. If that's wrong, check its list in content.json.")
        return
    send(channel(content, name), body)
    print(f"Posted {day}'s activity in #{name}.")


def video(content):
    from make_video import make
    settings = content["videos"]
    target = channel(content, settings["channel"])
    out = Path("todays-tiktok.mp4")
    item = make(out, content)
    send(target, {"content": "**Today's TikTok.** Save it, add a pris sound, post it. Caption:\n"
                             f"```\n{item['caption']} {settings['caption_end']}\n```"}, out)
    print(f"Sent today's video to #{settings['channel']}: {item['text']}")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    extra = sys.argv[2] if len(sys.argv) > 2 else None
    content = json.loads(Path(__file__).with_name("content.json").read_text(encoding="utf-8"))
    if mode not in ("video", "weekly", "songs"):
        sys.exit("Use: manager.py video, manager.py songs, or manager.py weekly [day]")
    if not os.environ.get("DISCORD_BOT_TOKEN"):
        print("DISCORD_BOT_TOKEN is missing. Add it under Settings > Secrets and variables > Actions.")
        # Scheduled runs skip quietly, so GitHub doesn't send a failure email every day before setup.
        sys.exit(0 if os.environ.get("GITHUB_EVENT_NAME") == "schedule" else 1)
    if mode == "video":
        video(content)
    elif mode == "songs":
        songs.count(api, content, server(content))
    else:
        weekly(content, extra)


if __name__ == "__main__":
    main()
