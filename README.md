# manager

Runs VX Bot for The PR1SVX Community, a pr1svx fan server.

- **Daily TikTok video:** makes a short vertical video every day and sends it to #mod-chat with a caption. Someone still has to post it on TikTok.
- **Weekly Discord posts:** a challenge on Monday, a poll on Wednesday, song of the week on Friday and a question on Sunday.

- **Song counting:** every half hour it checks what opted-in people are playing on Spotify. People opt in by reacting to the card in #song-of-the-week and opt out by removing the reaction. Only song names and counts are kept, never who played them, and they reset every Friday.

## Setup

Add VX Bot's token under **Settings > Secrets and variables > Actions** as `DISCORD_BOT_TOKEN`. Never put the token in a file.

On VX Bot's page in the Developer Portal, turn on **Presence Intent**. Song counting needs it.

To run something right now, go to **Actions**, pick a workflow and tap **Run workflow**.

## Changing things

- **Words:** edit `content.json`.
- **Song of the week:** `min_plays` in `content.json` is how many plays a song needs. Below that, the suggestion with the most reactions gets posted.
- **Video backgrounds:** put your own clips (.mp4, .mov, .webm or .mkv) in the `clips` folder. They play behind the text, without their sound. With no clips, the background is plain black. GitHub's website takes files up to 25 MB.

GitHub pauses scheduled workflows in public repos after 60 days with no changes. If that happens, turn them back on under **Actions**.

Font: Inter (SIL Open Font License 1.1).
