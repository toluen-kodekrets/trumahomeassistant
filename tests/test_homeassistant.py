import pytest

from truma import homeassistant as ha
from truma.heater import State
from truma.protocol import Settings, fault

EN = ha.Labels()
NO = ha.Labels("no", "diesel", 900)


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
    assert ha.parse(key, text, settings, EN) == expected


@pytest.mark.parametrize(
    "key, text, mode",
    [("mode", "cool", "off"), ("temperature", "35", "off"), ("temperature", "nan", "off"),
     ("temperature", "x", "off"), ("fan", "7", "heat"), ("fan", "eco", "fan_only"), ("other", "1", "off")],
)
def test_invalid_commands(key, text, mode):
    with pytest.raises(ValueError):
        ha.parse(key, text, Settings(mode), EN)


@pytest.mark.parametrize(
    "response, text",
    [
        ("0106f20200000000", "OK"),  # recorded from a healthy Combi D E
        ("0106f20205040000", "E504"),
        ("0106f20105040000", "W504"),
    ],
)
def test_fault_text(response, text):
    severity, number = fault(bytes.fromhex(response))
    assert ha.payload(Settings(), State(severity=severity, fault=number), EN)["fault"] == text


def test_every_template_key_is_published():
    data = ha.payload(Settings(), State(), EN)
    for config in ha.discovery(EN).values():
        for name, template in config.items():
            if name.endswith("template"):
                assert template.split("value_json.")[1].split(" ")[0] in data


def test_off_also_stops_hot_water():
    assert ha.parse("mode", "off", Settings("heat", water="eco"), NO) == {"mode": "off", "water": "off"}


def test_norwegian_labels():
    assert ha.parse("energy", "El - 900 W", Settings(), NO) == {"energy": "electric_900"}
    assert ha.parse("water", "Eco 40 °C", Settings(), NO) == {"water": "eco"}
    climate = ha.discovery(NO)["homeassistant/climate/truma_lin/heating/config"]
    assert climate["preset_modes"] == ["Diesel", "El - 900 W", "Diesel & 900 W"]
    assert climate["swing_modes"] == ["Av", "Eco 40 °C", "Hot 60 °C", "Boost"]


@pytest.mark.parametrize("label", ["El - 1800 W", "Diesel & 1800 W"])
def test_1800_watts_is_refused_when_limited(label):
    with pytest.raises(ValueError):
        ha.parse("energy", label, Settings(), NO)
    assert ha.parse("energy", label, Settings(), ha.Labels("no", "diesel", 1800))
