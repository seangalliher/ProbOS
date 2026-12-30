# Channels: Talk to ProbOS from Discord

One command starts ProbOS with its Discord bot:

    probos serve --discord

The bot runs inside the `serve` process, beside the HXI. A message from a user you have listed goes to the ship, and the answer comes back where the message was sent: a server channel, a thread or a direct message.

## Set It Up

**1. Install the Discord extra.**

    uv sync --extra discord

With pip: `pip install -e ".[discord]"`.

**2. Create the bot.** In the [Discord Developer Portal](https://discord.com/developers/applications), create an application and open its **Bot** page. Copy the token. Under **Privileged Gateway Intents**, turn on **Message Content Intent**; Discord refuses the connection without it. Then invite the bot to your server with the `bot` scope and the permissions **View Channels**, **Send Messages** and **Send Messages in Threads** (Discord applies Send Messages only outside threads).

**3. Give ProbOS the token.** Set it in the environment, or in the `.env` file ProbOS loads at startup:

    PROBOS_DISCORD_TOKEN=your-bot-token

This variable wins over `channels.discord.token` in the configuration file. The token controls the bot, so keep it out of version control.

**4. List who may use it.** In Discord, turn on Developer Mode (Settings, Advanced), right-click your name and copy your user ID. Add it to the [configuration file that loads](configuration.md#which-file-loads):

    channels:
      discord:
        enabled: false
        allowed_user_ids: [123456789012345678]
        allowed_channel_ids: []
        command_prefix: "!"
        mention_required: false

With `enabled: true` the bot starts on every `probos serve`, without the flag.

**5. Start it.** Run `probos serve --discord`. The console prints `Discord bot adapter started` when the adapter is up. The log says `Discord bot connected as ...` once Discord has accepted the token.

## Who Is Answered

`allowed_user_ids` is the gate. **An empty list answers no one.** A sender who is not listed gets no reply, and the log names that sender once, without the message.

A listed user can run most of the ship's slash commands, not only talk to it. List only people you would let use the console. `allow_all_users: true` gives the same access to everyone who can reach the bot.

`allowed_channel_ids` limits the bot to those channels; an empty list means every channel it can see. With `mention_required: true` it answers only when it is mentioned.

Pairing codes (`probos pairing`) do not admit anyone on Discord today. The list is the only gate.

## What You Can Send

| Message | What happens |
|---|---|
| plain text | the ship answers it as a request |
| `@callsign message` | goes to that crew member |
| `!status` | runs the slash command `/status`; `!help` lists the commands |

An answer over 2,000 characters arrives as several messages. A message with no text, such as an attachment alone, is ignored. A plain-text request that takes longer than 30 seconds is answered with "Request timed out".

## If It Does Not Answer

| You see | Do this |
|---|---|
| `Discord enabled but no token set` | set `PROBOS_DISCORD_TOKEN` (step 3) |
| `Discord adapter failed` | install the extra (step 1) |
| `Discord bot crashed` in the log | check the token and the Message Content Intent (steps 2 and 3) |
| `refused a message from sender` in the log | add that user ID to `allowed_user_ids` (step 4) |

`probos doctor` also checks the Discord settings. It looks for the token where `probos serve` does: in the environment (or `.env`), then in the configuration file. Its Discord line says whether a token was found, not what it is. With `enabled: false`, as in the example above, it reports the channel as disabled.

The [Configuration Reference](../development/config-reference.md) lists every `channels.discord` field.
