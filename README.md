# manager

Runs VX Bot for The PR1SVX Community, a pr1svx fan server.

- **Daily TikTok video:** makes a short vertical video every day and sends it to #mod-chat with a caption. Someone still has to post it on TikTok.
- **Weekly Discord posts:** a challenge on Monday, a poll on Wednesday, song of the week on Friday and a question on Sunday.

## Setup

Add VX Bot's token under **Settings > Secrets and variables > Actions** as `DISCORD_BOT_TOKEN`. Never put the token in a file.

To run something right now, go to **Actions**, pick a workflow and tap **Run workflow**.

## Changing things

- **Words:** edit `content.json`. In video text, `|` starts a new strip of paper.
- **Song of the week:** add songs to the empty `friday` list in `content.json`, like `["Song one", "Song two"]`. Fridays are skipped until then.
- **Video backgrounds:** put your own clips (.mp4, .mov, .webm or .mkv) in the `clips` folder. They play behind the text in black and white, without their sound. GitHub's website takes files up to 25 MB.

GitHub pauses scheduled workflows in public repos after 60 days with no changes. If that happens, turn them back on under **Actions**.

Fonts: Anton (SIL Open Font License 1.1) and Special Elite (Apache License 2.0).
