import re
import discord
import json
import os
from datetime import timedelta
from discord.ext import commands
from whitelist import is_whitelisted

from data import SETTINGS_FILE, MESSAGE_COUNTS as MESSAGE_COUNTS_FILE, SWEAR_STRIKES as SWEAR_STRIKES_FILE


def get_message_counts():
    if not os.path.exists(MESSAGE_COUNTS_FILE):
        return {}
    try:
        with open(MESSAGE_COUNTS_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {}


def save_message_counts(data):
    try:
        with open(MESSAGE_COUNTS_FILE, "w") as f:
            json.dump(data, f, indent=4)
    except Exception:
        pass


def get_swear_strikes():
    if not os.path.exists(SWEAR_STRIKES_FILE):
        return {}
    try:
        with open(SWEAR_STRIKES_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {}


def save_swear_strikes(data):
    try:
        with open(SWEAR_STRIKES_FILE, "w") as f:
            json.dump(data, f, indent=4)
    except Exception:
        pass


def get_settings():
    if not os.path.exists(SETTINGS_FILE):
        return {}
    try:
        with open(SETTINGS_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def build_word_pattern(words):
    escaped = [re.escape(w) for w in words if w.strip()]
    if not escaped:
        return None
    return re.compile(r"\b(" + "|".join(escaped) + r")\b", re.IGNORECASE)


class LoggingCog(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        words = bot.config.get("swear_words", [])
        self.pattern = build_word_pattern(words)

    async def get_log_channel(self, guild):
        settings = get_settings()
        channel_id = settings.get(str(guild.id), {}).get("antinuke_log_channel")
        if channel_id:
            return guild.get_channel(int(channel_id))
        return None

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return

        # ---- message counting (used by application role set) ----
        counts = get_message_counts()
        gid = str(message.guild.id)
        uid = str(message.author.id)
        counts.setdefault(gid, {})[uid] = counts[gid].get(uid, 0) + 1
        save_message_counts(counts)

        # ---- swear filter ----
        # Server owner and whitelisted users are exempt
        is_exempt = (
            message.author.id == message.guild.owner_id
            or is_whitelisted(self.bot, message.author.id)
        )
        if is_exempt or not self.pattern or not self.pattern.search(message.content):
            return

        matched = self.pattern.search(message.content).group(0)

        # Delete the message
        try:
            await message.delete()
        except (discord.Forbidden, discord.NotFound):
            pass

        # Track strikes (per guild per user)
        strikes = get_swear_strikes()
        strikes.setdefault(gid, {})
        strikes[gid][uid] = strikes[gid].get(uid, 0) + 1
        strike_count = strikes[gid][uid]
        save_swear_strikes(strikes)

        timed_out = False

        # 3rd+ strike → 3-hour timeout
        if strike_count >= 3:
            strikes[gid][uid] = 0  # reset after timeout
            save_swear_strikes(strikes)
            try:
                until = discord.utils.utcnow() + timedelta(hours=3)
                await message.author.timeout(until, reason="Automod: 3 swear word violations")
                timed_out = True
            except (discord.Forbidden, discord.HTTPException):
                pass

        # DM the offender
        if timed_out:
            dm_desc = (
                f"Your message in **{message.guild.name}** was deleted because it contained "
                f"a blocked word: `{matched}`\n\n"
                f"This was your **3rd violation** — you have been timed out for **3 hours**.\n"
                f"Please follow the server rules when you return."
            )
        else:
            dm_desc = (
                f"Your message in **{message.guild.name}** was deleted because it contained "
                f"a blocked word: `{matched}`\n\n"
                f"⚠️ Strike **{strike_count}/3** — on your 3rd violation you will be timed out for 3 hours."
            )

        dm_embed = discord.Embed(
            title="🤬 Watch your language!",
            description=dm_desc,
            color=discord.Color.red() if timed_out else discord.Color.orange(),
        )
        try:
            await message.author.send(embed=dm_embed)
        except discord.Forbidden:
            pass

        # Log to antinuke log channel
        log_channel = await self.get_log_channel(message.guild)
        if log_channel:
            action = "⏱️ Timed out 3 hours (3rd violation)" if timed_out else f"⚠️ Strike {strike_count}/3"
            log_embed = discord.Embed(
                title="🤬 Swear Word Deleted",
                description=(
                    f"**User:** {message.author.mention} (`{message.author}` — `{message.author.id}`)\n"
                    f"**Channel:** {message.channel.mention}\n"
                    f"**Flagged word:** `{matched}`\n"
                    f"**Action:** {action}\n"
                    f"**Original message:**\n> {message.content}"
                ),
                color=discord.Color.red(),
            )
            log_embed.set_thumbnail(url=message.author.display_avatar.url)
            log_embed.timestamp = discord.utils.utcnow()
            try:
                await log_channel.send(embed=log_embed)
            except discord.Forbidden:
                pass


async def setup(bot):
    await bot.add_cog(LoggingCog(bot))
