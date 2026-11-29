"""Night HUD theme: parchment becomes dark glass, ink stays readable, accents survive."""

import pytest

import hud_theme as theme

PARCHMENT = (253, 248, 229)
CARD_IDLE = (221, 226, 211)
INK = (33, 57, 57)
QUIET = (105, 123, 118)
HUD_TEXT_COLORS = [INK, QUIET, (78, 113, 103), (47, 128, 105), (160, 120, 54), (62, 82, 67), (147, 111, 46)]


def lightness(color):
    return (max(color) + min(color)) / 2


def contrast(first, second):
    """WCAG 2 contrast ratio between two sRGB colors."""

    def luminance(color):
        channels = []
        for value in color:
            value /= 255
            channels.append(value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4)
        return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_day_theme_changes_nothing():
    for color in (PARCHMENT, INK, QUIET, (48, 117, 105)):
        assert theme.surface("day", color) == color
        assert theme.ink("day", color) == color
        assert theme.edge("day", color) == color


def test_night_turns_parchment_into_dark_glass():
    for color in (PARCHMENT, CARD_IDLE, (239, 241, 220), (221, 233, 219)):
        mapped = theme.surface("night", color)
        assert lightness(mapped) < 70
        assert mapped[2] > mapped[0]  # cool slate, not brown


def test_night_turns_dark_teal_bars_into_slate_but_keeps_accents():
    assert theme.surface("night", (25, 67, 64)) == theme.NIGHT_SLATE
    assert theme.surface("night", (34, 73, 69)) == theme.NIGHT_SLATE
    for accent in ((48, 117, 105), (46, 99, 87), (59, 51, 91), (80, 113, 121)):
        assert theme.surface("night", accent) == accent


def test_night_ink_lightens_dark_text_and_leaves_light_text_alone():
    assert lightness(theme.ink("night", INK)) > 200
    assert 130 < lightness(theme.ink("night", QUIET)) < 200
    for light in ((255, 249, 229), (255, 242, 195), (171, 210, 189)):
        assert theme.ink("night", light) == light


@pytest.mark.parametrize("color", HUD_TEXT_COLORS)
def test_night_text_is_readable_on_night_panels(color):
    for panel in (PARCHMENT, CARD_IDLE, (25, 67, 64)):
        background = theme.surface("night", panel)
        assert contrast(theme.ink("night", color), background) >= 4.5


def test_night_edges_are_slate_but_gold_borders_survive():
    assert theme.edge("night", (219, 214, 195)) == theme.NIGHT_EDGE
    assert theme.edge("night", (83, 122, 99)) == theme.NIGHT_EDGE
    assert theme.edge("night", (224, 200, 139)) == (224, 200, 139)


def test_night_spell_cards_make_ready_spells_stand_out():
    ready_fill, ready_border = theme.card("night", ready=True, hover=False)
    idle_fill, idle_border = theme.card("night", ready=False, hover=False)
    assert lightness(ready_fill) > lightness(idle_fill)
    assert max(ready_border) - min(ready_border) > max(idle_border) - min(idle_border)
    assert theme.card("day", ready=True, hover=False)[0] == (255, 250, 232)


def test_unknown_theme_is_rejected():
    with pytest.raises(ValueError):
        theme.surface("sepia", PARCHMENT)


def test_meter_eases_toward_its_value_and_leaves_a_damage_trail():
    meter = theme.MeterState(100)
    shown, ghost = meter.update(60)
    assert 60 < shown < 100 and ghost == 100  # bar slides; trail shows what was lost
    for _ in range(12):
        shown, ghost = meter.update(60)
    assert shown == pytest.approx(60, abs=1)
    assert ghost == 100  # the trail waits before it drains
    for _ in range(120):
        shown, ghost = meter.update(60)
    assert shown == 60 and ghost == 60


def test_meter_trail_never_lags_behind_a_heal():
    meter = theme.MeterState(40)
    for _ in range(40):
        shown, ghost = meter.update(90)
    assert shown == pytest.approx(90, abs=1) and ghost >= shown
