"""
TipScreen Cog

Description:
The payment terminal tip prompt, as Discord components. Every option except
the highest one is politely declined, ephemerally, so only the lowballer sees it.
"""

import discord
from cogs.lancocog import LancoCog
from discord.ext import commands

TIP_OPTIONS = [15, 20, 25]
HIGHEST_TIP = max(TIP_OPTIONS)
SCREEN_COLOR = 0x1D4ED8
SCREEN_TIMEOUT = 30

# Escalating, indexed by how many times this user has already lowballed. The
# last one repeats forever.
REJECTIONS = [
    "That's below the suggested amount. Please try again.",
    "Declined. The terminal would like you to reconsider.",
    "Still below the suggested amount. The person behind you can see this screen.",
    "The terminal has all day. You do not. Please try again.",
    "This is being recorded. Please try again.",
]

ACCEPTED = "Approved. Thank you for your generosity."
ALREADY_TIPPED = "You've already tipped. The terminal remembers you fondly."


def rejection_for(attempts: int) -> str:
    """``attempts`` is how many times this user has already been declined."""
    return REJECTIONS[min(attempts, len(REJECTIONS) - 1)]


class TipButton(discord.ui.Button):
    def __init__(self, percentage: int):
        super().__init__(
            label=f"{percentage}%", style=discord.ButtonStyle.primary, row=0
        )
        self.percentage = percentage

    async def callback(self, interaction: discord.Interaction):
        await self.view.handle_selection(interaction, self.percentage)


class CustomTipModal(discord.ui.Modal, title="Custom Tip"):
    percentage = discord.ui.TextInput(
        label="Tip Percentage",
        placeholder="e.g. 30",
        min_length=1,
        max_length=5,
    )

    def __init__(self, view: "TipScreenView"):
        super().__init__()
        self.tip_view = view

    async def on_submit(self, interaction: discord.Interaction):
        try:
            pct = float(self.percentage.value.replace("%", "").strip())
        except ValueError:
            await interaction.response.send_message(
                "That isn't a number. Please try again.", ephemeral=True
            )
            return
        await self.tip_view.handle_selection(interaction, pct)


class TipScreenView(discord.ui.View):
    def __init__(self, cog: "TipScreen"):
        super().__init__(timeout=SCREEN_TIMEOUT)
        self.cog = cog
        self.message: discord.Message = None
        self.tippers: dict[int, str] = {}
        self.attempts: dict[int, int] = {}

        for percentage in TIP_OPTIONS:
            self.add_item(TipButton(percentage))

    # row 1 puts it under the percentages, which TipButton pins to row 0
    @discord.ui.button(label="Custom", style=discord.ButtonStyle.primary, row=1)
    async def custom_tip(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await interaction.response.send_modal(CustomTipModal(self))

    def build_embed(self) -> discord.Embed:
        embed = discord.Embed(title="Leave a tip?", color=SCREEN_COLOR)
        if self.tippers:
            embed.add_field(
                name="Approved", value="\n".join(self.tippers.values()), inline=False
            )
        embed.set_footer(text="Thank you for your business")
        return embed

    async def handle_selection(
        self, interaction: discord.Interaction, percentage: float
    ):
        user_id = interaction.user.id

        if percentage < HIGHEST_TIP:
            attempts = self.attempts.get(user_id, 0)
            self.attempts[user_id] = attempts + 1
            self.cog.record_activity("tip_declined", tip=f"{percentage:g}")
            await interaction.response.send_message(
                rejection_for(attempts), ephemeral=True
            )
            return

        if user_id in self.tippers:
            await interaction.response.send_message(ALREADY_TIPPED, ephemeral=True)
            return

        self.tippers[user_id] = f"{interaction.user.mention} tipped {percentage:g}%"
        self.cog.record_activity("tip_accepted", tip=f"{percentage:g}")
        await interaction.response.send_message(ACCEPTED, ephemeral=True)
        await self.refresh()

    async def refresh(self, embed: discord.Embed = None):
        if not self.message:
            return
        try:
            await self.message.edit(embed=embed or self.build_embed(), view=self)
        except discord.HTTPException as e:
            self.cog.logger.warning(f"Failed to update tip screen: {e}")

    async def on_timeout(self):
        for child in self.children:
            child.disabled = True
        embed = self.build_embed()
        embed.set_footer(text="This terminal is closed")
        await self.refresh(embed)


class TipScreen(
    LancoCog,
    name="TipScreen",
    description="The payment terminal tip prompt, as components",
):
    def __init__(self, bot: commands.Bot):
        super().__init__(bot)

    @commands.hybrid_command(name="tipscreen", description="Flip the tip screen around")
    async def tipscreen(self, ctx: commands.Context):
        """Present the tip screen. Anything but the highest option is declined."""
        view = TipScreenView(self)
        view.message = await ctx.send(embed=view.build_embed(), view=view)


async def setup(bot):
    await bot.add_cog(TipScreen(bot))
