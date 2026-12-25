import pytest

from truma import homeassistant as ha
from truma.heater import State
from truma.protocol import Settings


@pytest.mark.parametrize(
    "key, text, settings, expected",
    [
        ("mode", "heat", Settings(), {"mode": "heat"}),
        ("temperature", "21.0", Settings(), {"temperature": 21}),
        ("fan", "high", Settings("heat"), {"heat_fan": "high"}),
        ("fan", "7", Settings("fan_only"), {"vent_level": 7}),
        ("water", "Eco (40 °C)", Settings(), {"water": "eco"}),
        ("energy", "Mix 1800 W", Settings(), {"energy": "mix_1800"}),
    ],
)
def test_commands(key, text, settings, expected):
    assert ha.parse(key, text, settings) == expected


@pytest.mark.parametrize(
    "key, text, mode",
    [("mode", "cool", "off"), ("temperature", "35", "off"), ("temperature", "nan", "off"),
     ("temperature", "x", "off"), ("fan", "7", "heat"), ("fan", "eco", "fan_only"), ("other", "1", "off")],
)
def test_invalid_commands(key, text, mode):
    with pytest.raises(ValueError):
        ha.parse(key, text, Settings(mode))


def test_every_template_key_is_published():
    data = ha.payload(Settings(), State())
    for config in ha.discovery().values():
        for name, template in config.items():
            if name.endswith("template"):
                assert template.split("value_json.")[1].split(" ")[0] in data
