"""TipScreen tests.

What matters is the joke's rule: only the highest option is accepted, every
other one is declined ephemerally, and the decline escalates per user rather
than globally. Discord's plumbing is faked out, since none of it is the point.
"""

from types import SimpleNamespace

import pytest
from cogs.tipscreen.tipscreen import (
    HIGHEST_TIP,
    REJECTIONS,
    TIP_OPTIONS,
    TipScreenView,
    rejection_for,
)


class FakeResponse:
    def __init__(self):
        self.messages = []

    async def send_message(self, content, ephemeral=False):
        self.messages.append((content, ephemeral))


def fake_interaction(user_id: int):
    return SimpleNamespace(
        user=SimpleNamespace(id=user_id, mention=f"<@{user_id}>"),
        response=FakeResponse(),
    )


def make_view():
    cog = SimpleNamespace(
        record_activity=lambda *args, **kwargs: None,
        logger=SimpleNamespace(warning=lambda *args, **kwargs: None),
    )
    return TipScreenView(cog)


@pytest.mark.asyncio
async def test_every_option_below_the_highest_is_declined_ephemerally():
    for percentage in TIP_OPTIONS[:-1]:
        view = make_view()
        interaction = fake_interaction(1)

        await view.handle_selection(interaction, percentage)

        assert interaction.response.messages == [(REJECTIONS[0], True)]
        assert view.tippers == {}


@pytest.mark.asyncio
async def test_decline_copy_escalates_per_user():
    view = make_view()

    for expected in REJECTIONS[:3]:
        interaction = fake_interaction(1)
        await view.handle_selection(interaction, TIP_OPTIONS[0])
        assert interaction.response.messages == [(expected, True)]

    # a second user starts over rather than inheriting the first one's shame
    other = fake_interaction(2)
    await view.handle_selection(other, TIP_OPTIONS[0])
    assert other.response.messages == [(REJECTIONS[0], True)]


@pytest.mark.asyncio
async def test_highest_option_is_accepted_once_per_user():
    view = make_view()

    first = fake_interaction(1)
    await view.handle_selection(first, HIGHEST_TIP)
    assert view.tippers[1] == f"<@1> tipped {HIGHEST_TIP}%"
    assert first.response.messages[0][1] is True

    again = fake_interaction(1)
    await view.handle_selection(again, HIGHEST_TIP)
    assert len(view.tippers) == 1


@pytest.mark.asyncio
async def test_custom_above_the_highest_is_accepted():
    view = make_view()
    interaction = fake_interaction(1)

    await view.handle_selection(interaction, HIGHEST_TIP + 25)

    assert view.tippers[1] == f"<@1> tipped {HIGHEST_TIP + 25}%"
    assert interaction.response.messages[0][0] not in REJECTIONS


def test_rejection_for_saturates():
    assert rejection_for(99) == REJECTIONS[-1]
