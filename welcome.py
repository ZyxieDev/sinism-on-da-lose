import discord
import json
import os
from discord.ext import commands

from data import SETTINGS_FILE


def get_settings():
    if not os.path.exists(SETTINGS_FILE):
        return {}
    try:
        with open(SETTINGS_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {}


def save_settings(data):
    try:
        with open(SETTINGS_FILE, "w") as f:
            json.dump(data, f, indent=4)
    except Exception:
        pass


def get_guild(data, guild_id):
    gid = str(guild_id)
    if gid not in data:
        data[gid] = {}
    return data[gid]


def format_text(template: str, member: discord.Member) -> str:
    return (
        template
        .replace("{user}", member.mention)
        .replace("{username}", member.name)
        .replace("{server}", member.guild.name)
        .replace("{count}", str(member.guild.member_count))
    )


class Welcome(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # ── embed builders ───────────────────────────────────────────────────────

    def build_channel_embed(self, member: discord.Member, g: dict) -> discord.Embed:
        """Detailed guide embed posted in the welcome channel."""
        guild = member.guild
        embed = discord.Embed(
            title=f"👋 Welcome to {guild.name}, {member.name}!",
            description=(
                f"Hey {member.mention}, we're really glad to have you here! 🎉\n\n"
                f"Here's a quick guide to get you started:\n\n"
                f"📜 **Read the rules** — keep things chill for everyone.\n"
                f"💬 **Introduce yourself** — say hi in general, we don't bite!\n"
                f"🚀 **Boost the server** — get exclusive perks and rewards.\n\n"
                f"You're member **#{guild.member_count}** — welcome to the family. 💜"
            ),
            color=discord.Color.blurple(),
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        if guild.icon:
            embed.set_author(name=guild.name, icon_url=guild.icon.url)
        gif = self.bot.config.get("welcome_gif")
        if gif:
            embed.set_image(url=gif)
        embed.set_footer(text=f"{guild.name} • Powered by {self.bot.config.get('bot_name', 'sinism')}")
        return embed

    def build_dm_embed(self, member: discord.Member, g: dict) -> discord.Embed:
        """Simple welcome DM — always sent, no setup needed."""
        msg = g.get("welcome_message", "Welcome to **{server}**, {user}! 🎉")
        embed = discord.Embed(
            description=format_text(msg, member),
            color=discord.Color.green(),
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        gif = self.bot.config.get("welcome_gif")
        if gif:
            embed.set_image(url=gif)
        return embed

    def build_goodbye_embed(self, member: discord.Member, g: dict) -> discord.Embed:
        """Embed posted in the goodbye channel."""
        msg = g.get("goodbye_message", "**{username}** has left **{server}**. Goodbye! 👋")
        embed = discord.Embed(
            description=format_text(msg, member),
            color=discord.Color.red(),
        )
        embed.set_thumbnail(url=member.display_avatar.url)
        gif = self.bot.config.get("goodbye_gif")
        if gif:
            embed.set_image(url=gif)
        return embed

    # ── listeners ────────────────────────────────────────────────────────────

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        data = get_settings()
        g = get_guild(data, member.guild.id)

        # 1. Channel welcome embed (only if a channel has been set)
        channel_id = g.get("welcome_channel")
        if channel_id:
            channel = member.guild.get_channel(int(channel_id))
            if channel:
                try:
                    await channel.send(embed=self.build_channel_embed(member, g))
                except discord.Forbidden:
                    pass

        # 2. DM welcome embed — always on, no setup required
        try:
            await member.send(embed=self.build_dm_embed(member, g))
        except discord.Forbidden:
            pass  # member has DMs closed — silently skip

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member):
        data = get_settings()
        g = get_guild(data, member.guild.id)
        channel_id = g.get("goodbye_channel") or g.get("welcome_channel")
        if not channel_id:
            return
        channel = member.guild.get_channel(int(channel_id))
        if not channel:
            return
        try:
            await channel.send(embed=self.build_goodbye_embed(member, g))
        except discord.Forbidden:
            pass

    # ── setup commands ───────────────────────────────────────────────────────

    @commands.group(name="welcome", invoke_without_command=True)
    @commands.has_permissions(administrator=True)
    async def welcome(self, ctx):
        await ctx.send(
            f"**Welcome commands:**\n"
            f"`{ctx.prefix}welcome channel set #channel` — set welcome channel\n"
            f"`{ctx.prefix}welcome channel disable` — disable channel welcome messages\n"
            f"`{ctx.prefix}welcome message set <msg>` — custom channel message\n"
            f"`{ctx.prefix}welcome goodbye set #channel` — set goodbye channel\n"
            f"`{ctx.prefix}welcome goodbye disable` — disable goodbye messages\n"
            f"`{ctx.prefix}welcome test` — test welcome (channel embed + DM) on yourself\n"
            f"`{ctx.prefix}welcome test goodbye` — test goodbye embed on yourself\n\n"
            f"ℹ️ The welcome DM is always on by default — no setup needed.\n"
            f"Variables: `{{user}}` `{{username}}` `{{server}}` `{{count}}`"
        )

    # channel subgroup
    @welcome.group(name="channel", invoke_without_command=True)
    @commands.has_permissions(administrator=True)
    async def welcome_channel(self, ctx):
        await ctx.send(
            f"Use `{ctx.prefix}welcome channel set #channel` or "
            f"`{ctx.prefix}welcome channel disable`."
        )

    @welcome_channel.command(name="set")
    @commands.has_permissions(administrator=True)
    async def welcome_channel_set(self, ctx, channel: discord.TextChannel):
        data = get_settings()
        g = get_guild(data, ctx.guild.id)
        g["welcome_channel"] = channel.id
        save_settings(data)
        await ctx.send(f"✅ Welcome messages will now be sent in {channel.mention}.")

    @welcome_channel.command(name="disable")
    @commands.has_permissions(administrator=True)
    async def welcome_channel_disable(self, ctx):
        data = get_settings()
        g = get_guild(data, ctx.guild.id)
        g.pop("welcome_channel", None)
        save_settings(data)
        await ctx.send("✅ Welcome channel messages disabled.")

    # message subgroup
    @welcome.group(name="message", invoke_without_command=True)
    @commands.has_permissions(administrator=True)
    async def welcome_message(self, ctx):
        await ctx.send(f"Use `{ctx.prefix}welcome message set <your message>`.")

    @welcome_message.command(name="set")
    @commands.has_permissions(administrator=True)
    async def welcome_message_set(self, ctx, *, message: str):
        data = get_settings()
        g = get_guild(data, ctx.guild.id)
        g["welcome_message"] = message
        save_settings(data)
        await ctx.send(f"✅ Welcome channel message updated to:\n> {message}")

    # goodbye subgroup
    @welcome.group(name="goodbye", invoke_without_command=True)
    @commands.has_permissions(administrator=True)
    async def welcome_goodbye(self, ctx):
        await ctx.send(
            f"Use `{ctx.prefix}welcome goodbye set #channel` or "
            f"`{ctx.prefix}welcome goodbye disable`."
        )

    @welcome_goodbye.command(name="set")
    @commands.has_permissions(administrator=True)
    async def welcome_goodbye_set(self, ctx, channel: discord.TextChannel):
        data = get_settings()
        g = get_guild(data, ctx.guild.id)
        g["goodbye_channel"] = channel.id
        save_settings(data)
        await ctx.send(f"✅ Goodbye messages will now be sent in {channel.mention}.")

    @welcome_goodbye.command(name="disable")
    @commands.has_permissions(administrator=True)
    async def welcome_goodbye_disable(self, ctx):
        data = get_settings()
        g = get_guild(data, ctx.guild.id)
        g.pop("goodbye_channel", None)
        save_settings(data)
        await ctx.send("✅ Goodbye messages disabled.")

    # test command
    @welcome.group(name="test", invoke_without_command=True)
    @commands.has_permissions(administrator=True)
    async def welcome_test(self, ctx):
        """Fires the full welcome flow (channel embed + DM) targeting the admin who ran the command."""
        data = get_settings()
        g = get_guild(data, ctx.guild.id)
        member = ctx.author
        results = []

        # Channel embed
        channel_id = g.get("welcome_channel")
        if channel_id:
            channel = ctx.guild.get_channel(int(channel_id))
            if channel:
                try:
                    await channel.send(embed=self.build_channel_embed(member, g))
                    results.append(f"✅ Welcome embed sent to {channel.mention}.")
                except discord.Forbidden:
                    results.append(f"❌ Missing permission to send in {channel.mention}.")
            else:
                results.append("❌ Welcome channel not found (was it deleted?).")
        else:
            results.append("⚠️ No welcome channel set — channel embed skipped.")

        # DM
        try:
            await member.send(embed=self.build_dm_embed(member, g))
            results.append("✅ Welcome DM sent to your DMs.")
        except discord.Forbidden:
            results.append("❌ Couldn't DM you — your DMs are closed.")

        await ctx.send("\n".join(results))

    @welcome_test.command(name="goodbye")
    @commands.has_permissions(administrator=True)
    async def welcome_test_goodbye(self, ctx):
        """Fires the goodbye embed in the configured goodbye channel."""
        data = get_settings()
        g = get_guild(data, ctx.guild.id)
        member = ctx.author

        channel_id = g.get("goodbye_channel") or g.get("welcome_channel")
        if not channel_id:
            await ctx.send(
                "⚠️ No goodbye or welcome channel set.\n"
                f"Use `{ctx.prefix}welcome goodbye set #channel` first."
            )
            return

        channel = ctx.guild.get_channel(int(channel_id))
        if not channel:
            await ctx.send("❌ Goodbye channel not found (was it deleted?).")
            return

        try:
            await channel.send(embed=self.build_goodbye_embed(member, g))
            await ctx.send(f"✅ Goodbye embed sent to {channel.mention}.")
        except discord.Forbidden:
            await ctx.send(f"❌ Missing permission to send in {channel.mention}.")


async def setup(bot):
    await bot.add_cog(Welcome(bot))
