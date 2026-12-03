# Imports
import discord
import os
import io
import datetime as dt
import logging
import time
import aiohttp
from zoneinfo import ZoneInfo
from discord import app_commands
from discord.ext import tasks
from dotenv import load_dotenv
from PIL import Image, ImageDraw
import timeparse
import gamesearch
import table
import songsearch
load_dotenv()

log = logging.getLogger("sessionbot")

''' - - - - - - - - - Settings  - - - - - - - - -'''
SERVER_ID = int(os.getenv("SERVER_ID", 0))   # your server's id, set in .env
MAX_SESSIONS = 3            # how many sessions can be scheduled at once
REMINDER_LEAD = 10 * 60     # ping attendees this many seconds before the start
MAX_MENTIONS = 20           # how many names the box lists
SOTD_CHANNEL = "song-of-the-day"   # made automatically if it isn't there yet
SOTD_TIMEZONE = ZoneInfo("Europe/London")   # 9am is 9am here, summer or winter
AVATAR_SIZE = 64
AVATAR_GAP = 8
MAX_AVATARS = 10
AVATAR_CACHE = {}

''' - - - - - - - - - Client and other setups  - - - - - - - - -'''
intents = discord.Intents.default()
intents.members = True
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)

''' - - - - - - - - - Checking if login is complete  - - - - - - - - -'''
@client.event
async def on_ready():
    for guild in client.guilds:
        log.info("connected to guild %s (id %s)", guild.name, guild.id)
    tree.copy_global_to(guild=discord.Object(id=SERVER_ID))
    await tree.sync(guild=discord.Object(id=SERVER_ID))
    if not reminder_loop.is_running():
        reminder_loop.start()
    if not sotd_loop.is_running():
        sotd_loop.start()
    log.info("logged in as %s", client.user)

''' - - - - - - - - - Welcomes new member  - - - - - - - - -'''
@client.event
async def on_member_join(member):
    channel = discord.utils.get(member.guild.text_channels, name="welcome-and-rules")
    if channel:
        await channel.send(f"Welcome to the server, {member.mention}!")
    else:
        log.warning("welcome-and-rules channel not found in %s", member.guild.id)

''' - - - - - - - - - Testing interaction  - - - - - - - - -'''
@tree.command(name="hello", description="Say hello to the bot")
async def hello(interaction: discord.Interaction):
    await interaction.response.send_message(f'Hello, {interaction.user.name}!')

''' - - - - - - - - - Looking up users  - - - - - - - - -'''
async def resolve_user(user_id, guild=None):
    if guild:
        member = guild.get_member(user_id)
        if member:
            return member
    user = client.get_user(user_id)
    if user:
        return user
    try:
        return await client.fetch_user(user_id)
    except discord.HTTPException as e:
        log.info("user %s not found (%s); shown as a mention", user_id, e.status)
        return None

''' - - - - - - - - - Avatar strip for attendees  - - - - - - - - -'''
async def avatar_strip(users):
    """Paste everyone's pfp into one small row, as an attachable PNG."""
    users = [u for u in users if u][:MAX_AVATARS]
    if not users:
        return None

    urls = [u.display_avatar.replace(format="png", size=AVATAR_SIZE).url for u in users]
    missing = {url for url in urls if url not in AVATAR_CACHE}
    if missing:
        async with aiohttp.ClientSession() as http:
            for url in missing:
                try:
                    async with http.get(url) as resp:
                        if resp.status == 200:
                            AVATAR_CACHE[url] = await resp.read()
                except aiohttp.ClientError as e:
                    log.warning("avatar download failed for %s: %r", url, e)

    pics = [AVATAR_CACHE[url] for url in urls if url in AVATAR_CACHE]
    if not pics:
        return None

    width = len(pics) * AVATAR_SIZE + (len(pics) - 1) * AVATAR_GAP
    canvas = Image.new("RGBA", (width, AVATAR_SIZE), (0, 0, 0, 0))
    mask = Image.new("L", (AVATAR_SIZE, AVATAR_SIZE), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, AVATAR_SIZE - 1, AVATAR_SIZE - 1), fill=255)
    for i, raw in enumerate(pics):
        pic = Image.open(io.BytesIO(raw)).convert("RGBA").resize((AVATAR_SIZE, AVATAR_SIZE))
        canvas.paste(pic, (i * (AVATAR_SIZE + AVATAR_GAP), 0), mask)

    buf = io.BytesIO()
    canvas.save(buf, "PNG")
    buf.seek(0)
    return discord.File(buf, filename="attending.png")

''' - - - - - - - - - Join / leave buttons  - - - - - - - - -'''
class AttendButton(discord.ui.DynamicItem[discord.ui.Button], template=r"session_(?P<action>join|leave):(?P<sid>\d+)"):
    def __init__(self, session_id, action):
        self.session_id = session_id
        self.action = action
        joining = action == "join"
        super().__init__(
            discord.ui.Button(
                label="Join" if joining else "Leave",
                emoji="🎮" if joining else "🚪",
                style=discord.ButtonStyle.success if joining else discord.ButtonStyle.secondary,
                custom_id=f"session_{action}:{session_id}",
            )
        )

    @classmethod
    async def from_custom_id(cls, interaction, item, match, /):
        return cls(int(match["sid"]), match["action"])

    async def callback(self, interaction):
        if table.get_session(self.session_id) is None:
            await interaction.response.send_message("That session no longer exists.", ephemeral=True)
            return

        already_in = table.is_attending(self.session_id, interaction.user.id)
        if self.action == "join":
            if already_in:
                await interaction.response.send_message("You're already in this session.", ephemeral=True)
                return
            table.attending(self.session_id, interaction.user.id)
            note = "You're in!"
        else:
            if not already_in:
                await interaction.response.send_message("You're not in this session.", ephemeral=True)
                return
            table.leave(self.session_id, interaction.user.id)
            note = "You've left this session."

        view, strip = await render_session(self.session_id, interaction.guild)
        await interaction.response.edit_message(view=view, attachments=[strip] if strip else [])
        await interaction.followup.send(note, ephemeral=True)
        await sync_session_message(self.session_id, interaction.guild, interaction.message.id)

''' - - - - - - - - - The session box  - - - - - - - - -'''
class SessionView(discord.ui.LayoutView):
    def __init__(self, session_id, game, starts_at, creator, attendee_ids=(), strip=False):
        super().__init__(timeout=None)
        box = discord.ui.Container(accent_colour=discord.Color.blue())

        header = f"## {game}\nJoin {creator} for this session!"
        icon = gamesearch.get_icon_url(game)
        if icon:
            box.add_item(discord.ui.Section(
                discord.ui.TextDisplay(header),
                accessory=discord.ui.Thumbnail(icon),
            ))
        else:
            box.add_item(discord.ui.TextDisplay(header))

        box.add_item(discord.ui.TextDisplay(
            f"**Date**  <t:{starts_at}:F>\n**Time**  <t:{starts_at}:R>"
        ))

        if attendee_ids:
            box.add_item(discord.ui.TextDisplay(
                f"**Attending ({len(attendee_ids)})**\n"
                + " ".join(f"<@{u}>" for u in attendee_ids[:MAX_MENTIONS])
            ))
        if strip:
            box.add_item(discord.ui.MediaGallery(
                discord.MediaGalleryItem("attachment://attending.png")
            ))

        box.add_item(discord.ui.Separator())
        box.add_item(discord.ui.ActionRow(
            AttendButton(session_id, "join"),
            AttendButton(session_id, "leave"),
        ))
        self.add_item(box)

client.add_dynamic_items(AttendButton)

''' - - - - - - - - - Drawing and updating a session  - - - - - - - - -'''
async def render_session(session_id, guild=None):
    row = table.get_session(session_id)
    if row is None:
        return None, None
    game, starts_at, creator_id = row[1], row[2], row[4]

    attendee_ids = table.attendees(session_id)
    users = [await resolve_user(u, guild) for u in attendee_ids]
    strip = await avatar_strip(users)

    creator = await resolve_user(creator_id, guild)
    name = creator.name if creator else f"<@{creator_id}>"
    view = SessionView(session_id, game, starts_at, name, attendee_ids, strip is not None)
    return view, strip

async def sync_session_message(session_id, guild, already_edited=None):
    row = table.get_session(session_id)
    if row is None:
        return
    channel_id, message_id = row[3], row[5]
    if not message_id or message_id == already_edited:
        return
    channel = client.get_channel(channel_id)
    if channel is None:
        return
    try:
        msg = await channel.fetch_message(message_id)
        view, strip = await render_session(session_id, guild)
        await msg.edit(view=view, attachments=[strip] if strip else [])
    except discord.HTTPException as e:
        log.warning("could not update session %s message %s: %r", session_id, message_id, e)

''' - - - - - - - - - Schedule gaming session  - - - - - - - - -'''
def cap_message(scheduled):
    return (f"There are already {MAX_SESSIONS} sessions scheduled. "
            f"You can add another once the next one starts (<t:{scheduled[0][2]}:R>).")

@tree.command(name="session", description="Schedule gaming session")
@app_commands.describe(
    game="What game will you be playing?",
    date="What is the date you will be playing on?",
    time="What is the time the session will begin?",
)
async def session(interaction, game: str, date: str, time: str) -> None:
    try:
        when = timeparse.parse(date,time)
    except ValueError as e:
        await interaction.response.send_message(str(e), ephemeral=True)
        return
    if when < dt.datetime.now(timeparse.LONDON):
        await interaction.response.send_message("That's in the past", ephemeral=True)
        return

    scheduled = table.upcoming()
    if len(scheduled) >= MAX_SESSIONS:   # quick, private refusal for the usual case
        await interaction.response.send_message(cap_message(scheduled), ephemeral=True)
        return

    await interaction.response.defer()
    # Another /session may have run while we awaited defer(), so the cap is checked
    # again inside the insert itself (R4: the check and the insert are one statement).
    session_id = table.add_session_if_room(
        game, int(when.timestamp()), interaction.channel_id, interaction.user.id, MAX_SESSIONS
    )
    if session_id is None:
        await interaction.followup.send(cap_message(table.upcoming()))
        return
    table.attending(session_id, interaction.user.id)

    view, strip = await render_session(session_id, interaction.guild)
    msg = await interaction.followup.send(view=view, file=strip or discord.utils.MISSING, wait=True)
    table.set_message_id(session_id, msg.id)

@session.autocomplete("game")
async def game_autocomplete(interaction, current: str):
    return [
        app_commands.Choice(name=g["name"], value=g["name"])
        for g in gamesearch.search(current)
    ]

''' - - - - - - - - - List the scheduled sessions  - - - - - - - - -'''
@tree.command(name="upcoming", description="upcoming session")
async def upcoming(interaction: discord.Interaction):
    rows = table.upcoming()
    if not rows:
        await interaction.response.send_message("Nothing scheduled.", ephemeral=True)
        return
    await interaction.response.defer()
    for r in rows[:MAX_SESSIONS]:
        view, strip = await render_session(r[0], interaction.guild)
        await interaction.followup.send(view=view, file=strip or discord.utils.MISSING)

''' - - - - - - - - - Ping attendees 10 minutes before  - - - - - - - - -'''
@tasks.loop(seconds=30)
async def reminder_loop():
    for row in table.due_for_reminder(REMINDER_LEAD):
        session_id, channel_id = row[0], row[3]
        table.mark_reminded(session_id)         

        attendees = table.attendees(session_id)
        if not attendees:
            continue

        channel = client.get_channel(channel_id)
        if channel is None:
            try:
                channel = await client.fetch_channel(channel_id)
            except discord.HTTPException as e:
                log.warning("reminder for session %s skipped, channel %s unavailable: %r", session_id, channel_id, e)
                continue

        mentions = " ".join(f"<@{u}>" for u in attendees)
        try:
            await channel.send(f"Session begins soon. Join the voice channel! {session_id}: {mentions}")
        except discord.HTTPException as e:
            log.warning("reminder for session %s not sent (not retried): %r", session_id, e)
            continue
        # R7 evidence: one line per reminder with how late it went out
        due_at = row[2] - REMINDER_LEAD
        sent_at = time.time()
        log.info("reminder session=%s due_at=%d sent_at=%.1f late_s=%.1f", session_id, due_at, sent_at, sent_at - due_at)

@reminder_loop.before_loop
async def before_reminder_loop():
    await client.wait_until_ready()

''' - - - - - - - - - Song of the day  - - - - - - - - -'''
async def sotd_channel():
    """Find the song of the day channel, making it if the server hasn't got one."""
    guild = client.get_guild(SERVER_ID)
    if guild is None:
        log.error("server %s not found; song of the day skipped", SERVER_ID)
        return None

    channel = discord.utils.get(guild.text_channels, name=SOTD_CHANNEL)
    if channel is None:
        try:
            channel = await guild.create_text_channel(SOTD_CHANNEL)
            log.info("created #%s", SOTD_CHANNEL)
        except discord.Forbidden:
            log.error("no permission to create #%s", SOTD_CHANNEL)
            return None
    return channel

def sotd_embed(song, art_url=None):
    embed = discord.Embed(
            title= song["track_name"],
            description=f"by **{song['artist']}**",
            color=discord.Color.green()
    )
    if art_url:
        embed.set_thumbnail(url=art_url)
    embed.set_author(name="Song of the day")
    embed.add_field(name= "Album", value= song["album_name"], inline=True)
    embed.add_field(name= "Genre", value= song["track_genre"].replace("-", " ").title(), inline=True)
    return embed

@tasks.loop(time=dt.time(hour=9, minute=0, tzinfo=SOTD_TIMEZONE))
async def sotd_loop():
    today = dt.datetime.now(SOTD_TIMEZONE).date()

    channel = await sotd_channel()
    if channel is None:
        return

    song = songsearch.random_song()
    if not table.add_sotd(today.isoformat(), song["track_id"]):
        return

    art_url = await songsearch.get_album_art(song["track_id"])
    if art_url is None:
        log.info("song of the day %s posted without album art", song["track_id"])
    await channel.send(embed=sotd_embed(song, art_url))

@sotd_loop.before_loop
async def before_sotd_loop():
    await client.wait_until_ready()

def main():
    if not SERVER_ID:
        raise SystemExit("Set SERVER_ID in your .env file (see .env.example)")
    table.connect()
    # discord.py sets up logging to stderr (timestamp, level, logger name); our "sessionbot" lines use it too
    client.run(os.getenv("DISCORD_BOT_TOKEN"), root_logger=True)

# Only start the bot when run directly, so tests can import this file.
if __name__ == "__main__":
    main()
