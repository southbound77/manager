"""Song of the week for The PR1SVX Community.

People opt in by reacting to the card in #song-of-the-week, and opt out by taking the reaction off.
Every half hour, count() looks at what opted-in people are playing on Spotify at that moment and adds
one to each song. Only song names and counts are saved. Who played them never is.
"""
import datetime
import json
import os
import urllib.parse
from pathlib import Path

TALLY = Path(__file__).parent / "data" / "songs.json"
GATEWAY = "wss://gateway.discord.gg/?v=10&encoding=json"
INTENTS = (1 << 0) | (1 << 8)  # servers and presences
LIGHT, DARK = 0xEEEEEE, 0x111111


def load():
    try:
        return json.loads(TALLY.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        return {}


def save(tally):
    TALLY.parent.mkdir(exist_ok=True)
    TALLY.write_text(json.dumps(tally, ensure_ascii=False), encoding="utf-8")


def opted_in(api, song):
    emoji = urllib.parse.quote(song["emoji"])
    people, after = set(), "0"
    while True:
        page = api("GET", f"/channels/{song['channel_id']}/messages/{song['card_id']}/reactions/{emoji}?limit=100&after={after}")
        people |= {u["id"] for u in page if not u.get("bot")}
        if len(page) < 100:
            return people
        after = page[-1]["id"]


def presences(guild_id):
    """Connects to Discord just long enough to see who's online and what they're playing."""
    from websockets.exceptions import ConnectionClosed
    from websockets.sync.client import connect
    try:
        with connect(GATEWAY, max_size=None, open_timeout=30) as ws:
            json.loads(ws.recv(timeout=30))
            ws.send(json.dumps({"op": 2, "d": {
                "token": os.environ["DISCORD_BOT_TOKEN"].strip(), "intents": INTENTS,
                "properties": {"os": "linux", "browser": "manager", "device": "manager"},
            }}))
            while True:
                event = json.loads(ws.recv(timeout=30))
                if event["op"] == 9:
                    raise SystemExit("Discord turned the connection down. It'll try again next time.")
                if event.get("t") == "GUILD_CREATE" and event["d"]["id"] == guild_id:
                    return event["d"].get("presences", [])
    except ConnectionClosed as err:
        code = err.rcvd.code if err.rcvd else None
        raise SystemExit({
            4004: "The bot token is wrong. Reset it on the bot's page and update the secret.",
            4014: "Turn on Presence Intent on VX Bot's page in the Developer Portal, then run this again.",
        }.get(code, f"Discord closed the connection ({code})."))
    except TimeoutError:
        raise SystemExit("Discord took too long to answer. It'll try again next time.")


def add_up(tally, found, people):
    for p in found:
        if p["user"]["id"] not in people:
            continue
        for act in p.get("activities", []):
            if act.get("name") == "Spotify" and act.get("type") == 2 and act.get("sync_id"):
                song = tally.setdefault(act["sync_id"], {"title": act.get("details") or "Unknown song",
                                                         "artist": act.get("state") or "Unknown artist", "plays": 0})
                song["plays"] += 1
                break
    return tally


def count(api, content, guild_id):
    people = opted_in(api, content["song"])
    if not people:
        print("Nobody has opted in yet.")
        return
    before = load()
    total = sum(s["plays"] for s in before.values())
    tally = add_up(before, presences(guild_id), people)
    save(tally)
    print(f"Added {sum(s['plays'] for s in tally.values()) - total} plays. {len(tally)} songs so far this week.")


def clean(text):
    for ch in "\\*_`~|[]<>#":
        text = text.replace(ch, "\\" + ch)
    return text


def best_suggestion(api, song):
    """The message from the last week with the most reactions."""
    since = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=7)
    best, most = None, 0
    for m in api("GET", f"/channels/{song['channel_id']}/messages?limit=100"):
        if m["author"].get("bot") or m.get("webhook_id") or m["type"] not in (0, 19):
            continue
        if datetime.datetime.fromisoformat(m["timestamp"]) < since:
            continue
        reactions = sum(r["count"] for r in m.get("reactions", []))
        if reactions > most:
            best, most = m, reactions
    return best


def post(api, send, content):
    song = content["song"]
    rate = {"color": DARK, "description": "Rate it out of 10 and say why.\n\nDrop a song below for next week. "
                                          "Most reactions gets picked if there aren't enough plays."}
    tally = load()
    top_id, top = max(tally.items(), key=lambda kv: kv[1]["plays"], default=(None, None))
    if top and top["plays"] >= song["min_plays"]:
        link = f"https://open.spotify.com/track/{top_id}"
        send(song["channel_id"], {"embeds": [
            {"color": LIGHT, "description": f"-# Song of the week\n# {clean(top['title'])}\nby {clean(top['artist'])}"
                                            "\n\nWhat you all played the most."}, rate]})
        send(song["channel_id"], {"content": link})
        print(f"Posted {top['title']} by {top['artist']}.")
    else:
        pick = best_suggestion(api, song)
        if pick:
            send(song["channel_id"], {
                "embeds": [{"color": LIGHT, "description": "-# Song of the week\n# You picked this one\n"
                                                           "It got the most reactions."}, rate],
                "message_reference": {"message_id": pick["id"], "fail_if_not_exists": False}})
            print("Not enough plays, so posted the top suggestion.")
        else:
            send(song["channel_id"], {"embeds": [
                {"color": LIGHT, "description": "-# Song of the week\n# No song this week\n"
                                                "Not enough plays, and nobody suggested one."},
                {"color": DARK, "description": "Drop a song below. Most reactions wins next Friday."}]})
            print("No plays or suggestions this week.")
    save({})
