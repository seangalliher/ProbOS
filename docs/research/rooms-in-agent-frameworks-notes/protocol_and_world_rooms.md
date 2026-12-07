# Room Primitives in Communication Protocols, Virtual Worlds and Spatial Collaboration Tools

Scope: Matrix, LambdaMOO/MUDs, Gather, Discord, Slack, Microsoft Teams private channels (VR social spaces not covered; see Gaps). Researched 2026-12-03. "Cited Findings" are taken from the linked source (primary where possible). "Inferences" are my own reasoning, including what this means for an AI-agent workspace (quarters, shared conversation room, command room, library, training space).

## What state does a room carry, and how are membership and permissions expressed?

### Takeaway
The systems split in two. Matrix and LambdaMOO make the room a first-class object whose membership and permissions are part of its own state: signed state events in Matrix, object properties and verbs in MOO. Discord, Slack and Teams make the channel a child of a workspace (guild or team) and compute permissions from workspace roles plus per-channel overrides. Gather defines a "room" as a region of a map, made of tiles.

### Cited Findings
**Matrix (spec, primary)**
- A room's state is "a map of (event_type, state_key) to event_id"; events are linked into a DAG by `prev_events`, and `auth_events` "identifies the set of events which give the sender permission to send the event." `m.room.create` has no auth events. — [Matrix Server-Server API](https://spec.matrix.org/latest/server-server-api/)
- Rooms are replicated. PDUs are "broadcast from one homeserver to any others that have joined the same room", persisted as the room's history and state, and signed by the origin server so third parties can relay them. — [Matrix Server-Server API](https://spec.matrix.org/latest/server-server-api/)
- Merging DAG branches needs a state resolution algorithm, and both the algorithm and the authorization rules "depend on the room version". Events that fail the auth or prior-state checks are rejected. Events that fail only the current-state check are "soft-failed": they are not shown to clients, but they still take part in state resolution. Soft failure exists to stop users evading bans by referencing old parts of the DAG. — [Matrix Server-Server API](https://spec.matrix.org/latest/server-server-api/)
- `m.room.member` membership values: `invite`, `join`, `leave` (left or kicked; never-joined is treated as leave), `ban`, `knock` (asked to join). — [Matrix Client-Server API](https://spec.matrix.org/latest/client-server-api/)
- `m.room.join_rules` values: `public`, `invite`, `knock`, `restricted` (join without an invite if an allow condition, such as membership of another room or space, is met), `knock_restricted`, and `private` ("reserved without implementation"). — [Matrix Client-Server API](https://spec.matrix.org/latest/client-server-api/)
- `m.room.power_levels` is a single state event holding integer thresholds: `users_default` 0, `events_default` 0, `state_default` 50, `invite` 0, `kick` 50, `ban` 50, `redact` 50, `notifications.room` 50, plus per-event-type `events` and per-user `users` maps. If the event is absent (room versions 1–11), the creator has 100 and everyone else 0. In room version 12+, creators have effectively unlimited power, and the spec example sets `m.room.tombstone` (upgrade) above `state_default` (for example 150). — [Matrix Client-Server API](https://spec.matrix.org/latest/client-server-api/)
- Redacted state events still affect room state; a redacted `join` still leaves the user joined. — [Matrix Client-Server API](https://spec.matrix.org/latest/client-server-api/)
- Room upgrades: a new room's `m.room.create.predecessor` points at the old room, and the old room carries an `m.room.tombstone`. — [Matrix Client-Server API](https://spec.matrix.org/latest/client-server-api/)

**LambdaMOO (programmer's manual, primary)**
- Every object has built-in properties `name`, `owner`, `location`, `contents`, `programmer`, `wizard`, `r`, `w` and `f`, plus a parent and children. Inheritance gives an object all of its parent's properties. — [LambdaMOO Programmer's Manual](https://www.hayseed.net/MOO/manuals/ProgrammersManual.html)
- The server has no "room" type. Containment is the `location`/`contents` pair, and "only the move() function is able to change them". The LambdaCore "generic room" is an ordinary object that other rooms inherit from. — [LambdaMOO Programmer's Manual](https://www.hayseed.net/MOO/manuals/ProgrammersManual.html)
- Admission is a verb call on the destination. `move()` first calls `where:accept(what)`; if it returns false and the programmer is not a wizard, the move fails with `E_NACC`, and a missing `accept` counts as false. Then `old:exitfunc(what)` and `new:enterfunc(what)` run. — [LambdaMOO Programmer's Manual](https://www.hayseed.net/MOO/manuals/ProgrammersManual.html)
- Per-object bits: `r` lets non-owners list properties and verbs, `w` lets them add or delete them, and `f` (fertile) lets them create children. Properties carry `r`/`w`/`c` bits and verbs carry `r`/`w`/`x`/`d`. A verb runs with its owner's permissions. — [LambdaMOO Programmer's Manual](https://www.hayseed.net/MOO/manuals/ProgrammersManual.html)
- Players are objects with the player flag set, which only a wizard can change. `create()` checks the owner's `ownership_quota` and fails with `E_QUOTA` when it is exhausted. — [LambdaMOO Programmer's Manual](https://www.hayseed.net/MOO/manuals/ProgrammersManual.html)

**Discord (developer docs, primary)**
- Base permissions are @everyone's permissions OR'd with each role the member holds, and the guild owner has all permissions. Channel overwrites then apply in a fixed order: @everyone deny, @everyone allow, role denies, role allows, member deny, member allow. — [Discord Permissions](https://docs.discord.com/developers/topics/permissions)
- `VIEW_CHANNEL` gates seeing a channel and reading its messages. Denying it implicitly disables the channel's other permissions. `READ_MESSAGE_HISTORY` is a separate flag. — [Discord Permissions](https://docs.discord.com/developers/topics/permissions)

**Gather (support docs, primary)**
- Private Areas are drawn with "Private Area" tiles in the Mapmaker and have a Name and an optional Max Occupancy. Tiles with the same Name form one area and need not be adjacent. — [Gather: Meeting Rooms (Private Areas)](https://support.gather.town/hc/en-us/articles/15910385713684)
- Proximity A/V: "the audio and video of a person grows clearer as you walk closer to them and fades out as you walk away". — [Gather user manual (third-party gitbook)](https://zhangyz.gitbook.io/gather-users-manual/explore-the-space/proximity-a-v)

**Microsoft Teams (Microsoft Learn, primary, updated 2026-10)**
- A private channel is bound to its parent team for life: it "can't be moved to a different team" and can't be converted to or from a standard channel. Only team members can be added. The creator is the private channel owner, and only that owner adds or removes members. — [Teams private channels](https://learn.microsoft.com/en-us/microsoftteams/private-channels)
- Each private channel has its own SharePoint site, whose membership is synced from the channel and "can't be managed independently through SharePoint". — [Teams private channels](https://learn.microsoft.com/en-us/microsoftteams/private-channels)

### Inferences
- Matrix's design (state as a keyed map, a permission event that is itself state, every event pointing at the state that authorized it) is the most portable model for agent rooms. Each room becomes auditable: you can ask "under which power-levels event was this allowed?"
- MOO's `accept`/`enterfunc`/`exitfunc` hooks suit agent quarters well. The room object itself decides who may enter, and entering or leaving can trigger behavior (load context, log presence).
- Discord's ordered allow/deny overwrites are expressive but hard to reason about; sync drift between categories and channels (below) is a known source of mistakes.

### Gaps
- I did not fetch the Matrix room-version-specific authorization rules or the state resolution v2 algorithm.
- I did not fetch the full Slack and Gather permission matrices.

## How do admins or operators get access to private rooms, and is the member told?

### Takeaway
Every system gives operators some form of override, but the form differs. In Matrix, server admins act through server-side APIs and can grant themselves room power by sending an ordinary, visible room event. Discord's owner and `ADMINISTRATOR` simply bypass channel overwrites. Slack and Microsoft 365 route access through compliance exports and eDiscovery rather than in-app visibility. MOO wizards are exempt from most permission checks. None of the primary sources I read says that members are notified when an export or compliance read happens.

### Cited Findings
- Synapse (the main Matrix homeserver) admin API can list rooms, read room details, members and current state, and read room messages. Its Event Context API is "designed primarily to investigate abuse reports". — [Synapse Rooms Admin API](https://element-hq.github.io/synapse/latest/admin_api/rooms.html)
- Synapse `make_room_admin` grants "the highest power available" to a local user who is in the room. If that user is not in the room and the room is not public, it invites them instead. By default it grants the power to the calling server admin. — [Synapse Rooms Admin API](https://element-hq.github.io/synapse/latest/admin_api/rooms.html)
- Synapse Delete Room shuts the room down and removes local users. With `new_room_user_id`, members are moved to a new room that holds a message explaining the shutdown, where they get power level -10 and cannot speak. Without it, users "only leave the room without any information". `block` stops anyone rejoining and `purge` removes the data. Only local users are affected: "Users on other servers will be unaffected." — [Synapse Rooms Admin API](https://element-hq.github.io/synapse/latest/admin_api/rooms.html)
- The Matrix spec says redaction "cannot be undone, allowing server owners to delete the offending content from the databases", and server administrators may redact events sent by their own users. — [Matrix Client-Server API](https://spec.matrix.org/latest/client-server-api/)
- The Matrix client-server spec now lists admin endpoints `/_matrix/client/v1/admin/lock/{userId}`, `/admin/suspend/{userId}` and `/v3/admin/whois/{userId}`, and defines the `M_USER_SUSPENDED` error. — [Matrix Client-Server API](https://spec.matrix.org/latest/client-server-api/)
- LambdaMOO wizards are exempt from specific checks. A wizard can `move()` an object into a room whose `accept` refuses it; can `resume`/`kill_task` other people's tasks and list all `queued_tasks`; can `boot_player`; can read `connection_name()`; and alone can `shutdown`, `dump_database`, `set_player_flag` and change owners. The manual warns that wizard-owned verbs need care "since wizards are allowed to do just about anything". — [LambdaMOO Programmer's Manual](https://www.hayseed.net/MOO/manuals/ProgrammersManual.html)
- On Discord, `ADMINISTRATOR` "grants all permissions and bypasses channel overwrites", and the guild owner has all permissions. `MANAGE_THREADS` allows viewing all private threads. — [Discord Permissions](https://docs.discord.com/developers/topics/permissions)
- Slack exports by plan:
  - Free and Pro: Owners and Admins can export public channels only.
  - Business+: Owners must apply for and be approved to export "All channels and conversations" (public, private and DMs); approved exports can be scheduled.
  - Enterprise: Org Owners request self-serve export tools, including all-conversations and single-user exports.
  - The article does not mention member notification. — [Slack: Export your workspace data](https://slack.com/help/articles/201658943-Export-your-workspace-data)
- Slack's Discovery API (Enterprise only) gives Org Owners data "from the beginning of your organization's history", including edits and deletions "if preserved by retention policies or legal holds". It "may only be used for security and compliance use cases" and is consumed by eDiscovery and DLP partners such as Relativity, Smarsh, Global Relay and Nightfall. The article does not mention member notification. — [Slack: Guide to Discovery APIs](https://slack.com/help/articles/360002079527-A-guide-to-Slacks-Discovery-APIs)
- In Teams, team owners who are not members of a private channel can see it under Manage team but not its content, and they can delete or restore it. For the channel's SharePoint site, "People in the parent team and admins don't have access unless they're also channel members." Compliance copies of private-channel messages go to the group mailbox and are searchable through eDiscovery. — [Teams private channels](https://learn.microsoft.com/en-us/microsoftteams/private-channels)
- Gather admins and Mapmakers can create, rename and resize Private Areas and lock them (as Members can). The docs describe no special listen-in capability. Admins and Mods can, however, "spotlight" a user, which "broadcasts to everyone in the Room… even if they are in private areas". — [Gather Private Areas](https://support.gather.town/hc/en-us/articles/15910385713684); [Gather Spotlight](https://support.gather.town/hc/en-us/articles/15909798676628)

### Inferences
- The common pattern is a two-tier split. Operators do not see private rooms in the everyday UI (Teams owners, Gather admins, Slack admins on lower plans), but they can reach the content through an out-of-band compliance path (eDiscovery, exports, server database or admin API).
- Matrix's `make_room_admin` is unusually transparent: the power grant is a normal `m.room.power_levels` state change, so members' clients can see it. This is inferred from the protocol, since the Synapse doc does not describe the mechanism.
- For agent quarters, a Matrix-like rule fits: operator access is allowed but always written as a visible event in the room's own history, so the member knows. This avoids the silent-export pattern of Slack and M365.
- Gather's spotlight shows a "broadcast pierces privacy" primitive. An all-hands or command-room announcement mechanism should state explicitly that it reaches into quarters.

### Gaps
- I found no primary statement from Slack, Microsoft or Discord on whether users are notified of compliance exports or eDiscovery searches. I believe they are not, but have not verified it.
- I did not fetch the Discord audit-log, Slack audit-logs API or Teams admin-center details.
- Whether Synapse admins need room membership to read messages through the admin API is not stated in the doc.

## How is history scoped by room and by membership?

### Takeaway
Matrix makes history visibility an explicit, per-room state setting with four values evaluated against the user's membership at the time of each event. Teams and Discord give new members of a private space the full back history. MOO rooms keep no history by default: speech is delivered live to the room's contents.

### Cited Findings
- `m.room.history_visibility` values are `world_readable`, `shared`, `invited` and `joined`. A user is allowed to see an event if they were joined at that point, or if they were invited and the setting was `invited` or `shared`, or for anyone else if it was `shared`; otherwise access is denied. If the event is missing or unrecognized, it is treated as `shared`. — [matrix-doc history_visibility module (mirror of spec source)](https://git.sudo.is/matrix/matrix-doc/src/branch/old_master/content/client-server-api/modules/history_visibility.md)
- The room state and members endpoints return 403 if "You aren't a member of the room and weren't previously a member of the room". — [Matrix Client-Server API](https://spec.matrix.org/latest/client-server-api/)
- In encrypted rooms, `shared`/`world_readable` history has in practice behaved like `invited`, because senders don't share the keys for earlier messages; MSC3061 adds a `shared_history` key flag to fix this. — [MSC3061](https://git.sudo.is/matrix/matrix-doc/src/branch/main/proposals/3061-shareable-room-keys.md)
- Teams private channels: "when new members are added, they can see all conversations (even old conversations)". A user removed from the team is removed from all its private channels, but OneNote access granted through SharePoint is not revoked when they are removed. — [Teams private channels](https://learn.microsoft.com/en-us/microsoftteams/private-channels)
- Discord gates history with `READ_MESSAGE_HISTORY` separately from `VIEW_CHANNEL`, and timed-out members keep both. — [Discord Permissions](https://docs.discord.com/developers/topics/permissions)
- Slack Business+ scheduled exports "cover only the prior period". — [Slack: Export your workspace data](https://slack.com/help/articles/201658943-Export-your-workspace-data)

### Inferences
- Matrix's `joined` setting fits agent quarters (an agent sees only what happened while it was present), while `shared` fits a library or training space (newcomers read the archive).
- The Teams OneNote leak (membership removal not propagating to attached artifacts) is a concrete warning. Access to artifacts linked into a room must be derived from room membership, not granted separately.

### Gaps
- I did not verify LambdaCore's recording behavior (any per-room logs, `@paranoid` and similar player features) from a primary source.

## How are rooms grouped (spaces, categories) and navigated?

### Takeaway
Matrix spaces are rooms of type `m.space` that link child rooms through state events, so grouping and permissions are both expressed as room state. Discord categories group channels, and permissions follow a category only while a channel stays "synced" to it. Teams private channels are permanently nested in a team. MOO navigation is spatial: exits are objects that move you between rooms, and "look" describes the room's contents.

### Cited Findings
- The Matrix spec defines `m.space.child`/`m.space.parent` and a `GET /_matrix/client/v1/rooms/{roomId}/hierarchy` endpoint for walking a space tree. The `restricted` join rule lets membership of another room or space grant entry without an invite. — [Matrix Client-Server API](https://spec.matrix.org/latest/client-server-api/)
- Discord channel permissions are not inherited from their category. A channel is "synced" while its overwrites match the category's, and editing the channel de-syncs it. A category is viewable if any child channel is. Threads inherit their parent channel's permissions except `SEND_MESSAGES`, and viewing any thread needs `VIEW_CHANNEL` on the parent "even for users who are mentioned in or added to the thread". — [Discord Permissions](https://docs.discord.com/developers/topics/permissions)
- A Teams private channel inherits settings from the parent team when created, then diverges independently. Leaving the team removes the user from all of its private channels. — [Teams private channels](https://learn.microsoft.com/en-us/microsoftteams/private-channels)
- In Gather, a Space contains Rooms (map layers), and Private Areas are tiled regions within a Room. You can see who is in an area through the Participants panel, and you can share an area link or use "Request to join me" to pull someone in. — [Gather Private Areas](https://support.gather.town/hc/en-us/articles/15910385713684); [Gather Spotlight](https://support.gather.town/hc/en-us/articles/15909798676628)
- In MOO, an object's `location` is its room and the room's `contents` are what "look" reports. Rooms are specialized by inheriting from the generic room. — [LambdaMOO Programmer's Manual](https://www.hayseed.net/MOO/manuals/ProgrammersManual.html)

### Inferences
- A Matrix-style "space" (a container room whose state lists child rooms) maps cleanly onto the ship/workspace: a top-level space containing quarters, conversation room, command room, library and training rooms. `restricted` joins ("members of space X may enter") then give department or crew-wide access without per-room invites.
- The Discord sync/de-sync model is a cautionary example: implicit inheritance that silently stops after one edit tends to produce access drift.

### Gaps
- I did not fetch the full text of the Matrix spaces module (canonical-parent rules, `via`/`order` fields, suggested rooms).
- I did not fetch a primary source on LambdaCore exits (`$exit`, `@dig`) or `look` verbs; this section relies on general knowledge that I did not re-verify.

## What known problems or abuse patterns came from these models?

### Takeaway
The recurring problems are: administrators with unchecked power facing social decisions they did not want to make (LambdaMOO); permission inheritance that drifts silently (Discord category sync, Teams artifact access); replicated state that can be gamed or diverge (Matrix soft failure exists to stop ban evasion); and privacy layers that compliance paths quietly pierce.

### Cited Findings
- LambdaMOO governance: in December 1992 Pavel Curtis (Haakon) posted "LambdaMOO Takes a New Direction", saying wizards would act only as technicians and leave social decisions to players. A petition and ballot system followed, with wizards implementing passed petitions. The community could not reach consensus, and "Another New Direction" later restored wizard authority. — [Stanford CS181: The Government of LambdaMOO](https://cs.stanford.edu/people/eroberts/courses/cs181/projects/online-governance/governance-structures/lambda-moo.html); [Raph Koster, "On Trust, Part III"](https://www.raphkoster.com/?p=317). The date conflicts across sources (one dates the post to 1993); see [Wikipedia: LambdaMOO](https://en.wikipedia.org/wiki/LambdaMOO).
- Curtis's 1992 paper argues that features of the MUD medium itself (anonymity, persistence, and similar) have "significant effects on social phenomena", producing behavior not usually seen in real life. — [Curtis, "Mudding: Social Phenomena in Text-Based Virtual Realities" (EFF archive)](https://w2.eff.org/Net_culture/MOO_MUD_IRC/curtis_mudding.article)
- Julian Dibbell's "A Rape in Cyberspace" (1993) documents the Mr. Bungle incident, in which a user's "voodoo doll" object made other characters appear to perform acts in a public room; it led to the user being "toaded" (deleted) by a wizard. — [Dibbell 1993 (MIT mirror)](https://smg.media.mit.edu/library/dibbell1993.html). I did not fetch the text; the details are from general knowledge.
- Matrix soft failure exists to stop users evading bans by attaching events to old parts of the DAG. Servers can temporarily disagree on current state, and a later event can resolve to a state that includes an event one server had soft-failed. — [Matrix Server-Server API](https://spec.matrix.org/latest/server-server-api/)
- Synapse warns that deleting forward extremities is risky and should never be automated, which reflects DAG-health problems in practice. Room deletion affects only local users, so federated copies persist on other servers. — [Synapse Rooms Admin API](https://element-hq.github.io/synapse/latest/admin_api/rooms.html)
- Matrix redaction is irreversible yet does not undo state effects: a redacted join still leaves the user joined. — [Matrix Client-Server API](https://spec.matrix.org/latest/client-server-api/)
- Encrypted Matrix rooms broke the promised `shared` history semantics in practice (MSC3061). — [MSC3061](https://git.sudo.is/matrix/matrix-doc/src/branch/main/proposals/3061-shareable-room-keys.md)
- In Teams, removing a user from a private channel does not remove OneNote access granted through SharePoint. — [Teams private channels](https://learn.microsoft.com/en-us/microsoftteams/private-channels)
- A 1994 CHI panel on deviance in MUDs (Bruckman et al.) covered harassment and the means of controlling it. — [Bruckman CHI '94 panel PDF](https://faculty.cc.gatech.edu/%7Easb/papers/conference/bruckman-deviance-panel-chi94.pdf) (not fetched)

### Inferences
- The LambdaMOO arc is the closest historical analogue to an operator (the Captain) running a population of autonomous residents. Purely technical operators did not stick; legitimate social authority had to be designed in. This lines up with ProbOS's existing chain-of-command model.
- The Mr. Bungle case shows a specific risk for agent workspaces: an actor that can make output appear to come from others (spoofed attribution in a shared room). Every utterance in a room should carry a verifiable sender, as signed Matrix events do.
- Federation and replication complicate deletion and moderation. If agent rooms are ever shared ship-to-ship (federation), operator deletion will only be local, as in Synapse.

### Gaps
- I did not find sources on VR social-space moderation (VRChat Safety and Comfort shield, Horizon Worlds personal boundary and moderation); this area is not covered.
- I did not fetch Discord or Slack documentation on specific abuse patterns (raids, private-channel discovery bugs).
- I did not directly verify private-room handling in MUDs (player-built "homes", locked rooms, wizard `@sweep`/eavesdropping norms) in a primary source.
