"""Test suite for ThermoWorks devices."""

from datetime import datetime

from aiohttp import ClientSession
import pytest

from tests.client_test_object import ClientTestObject
from tests.client_test_data import (
    GET_DEVICES_API_BILLOWS_DISCONNECTED_BLOWING_RESPONSE,
    GET_DEVICES_API_BILLOWS_DISCONNECTED_PULSING_RESPONSE,
    GET_DEVICES_API_BILLOWS_DISCONNECTED_RESPONSE,
    GET_DEVICES_API_BILLOWS_NULL_STATE_RESPONSE,
    GET_DEVICES_API_BILLOWS_PAUSED_RESPONSE,
    GET_DEVICES_API_BILLOWS_PULSING_RESPONSE,
    GET_DEVICES_API_BILLOWS_UNKNOWN_RESPONSE,
    GET_DEVICES_API_NULLS_RESPONSE,
    GET_DEVICES_API_RESPONSE,
    GET_DEVICES_API_RFX_GATEWAY_RESPONSE,
    GET_DEVICES_API_RFX_MEAT_RESPONSE,
    TEST_THERMOWORKS_API_KEY,
)
from tests.core_test_object import CoreTestObject
from tests.test_data import (
    GET_DEVICE_FAN_STATE_RESPONSES,
    GET_DEVICE_WITH_DISCONNECTED_FAN_RESPONSE,
    GET_DEVICE_WITH_FAN_RESPONSE,
    GET_DEVICE_WITH_GATEWAY_RSSI_RESPONSE,
    TEST_DEVICE_ID_0,
    TEST_ID_TOKEN,
)
from thermoworks_cloud import ThermoworksClient, ThermoworksCloud
from thermoworks_cloud.models import FanState
from thermoworks_cloud.models.device import DevicesResponse
from thermoworks_cloud.auth import Auth


def iso_instant(datetime_input: datetime) -> str:
    """Format a model timestamp for comparison with the response fixture."""
    return datetime_input.isoformat(timespec="milliseconds").replace("+00:00", "Z")


async def _get_device_from_response(
    auth: Auth, core_test_object: CoreTestObject, response: dict
):
    """Return a parsed device from a mocked response."""
    core_test_object.expect_get_device(
        access_token=TEST_ID_TOKEN, device_serial=TEST_DEVICE_ID_0
    ).respond_with_json(response)

    return await ThermoworksCloud(auth).get_device(TEST_DEVICE_ID_0)


async def test_get_device_with_gateway_rssi(
    auth: Auth, core_test_object: CoreTestObject
):
    """Test parsing gateway RSSI from an RFX meat probe device."""
    device = await _get_device_from_response(
        auth, core_test_object, GET_DEVICE_WITH_GATEWAY_RSSI_RESPONSE
    )

    assert device.gateway_rssi == -55
    assert device.signal_strength == -55
    assert device.additional_properties is None


async def test_get_device_with_fan(auth: Auth, core_test_object: CoreTestObject):
    """Test parsing a connected fan accessory from a device."""
    device = await _get_device_from_response(
        auth, core_test_object, GET_DEVICE_WITH_FAN_RESPONSE
    )

    assert device.fan is not None
    assert device.fan.connected is True
    assert device.fan.connection is True
    assert device.fan.fan_channel == "1"
    assert device.fan.set_temp == 150
    assert device.fan.state == 1
    assert device.fan.state_name == "Blowing"


@pytest.mark.parametrize(
    ("state", "state_name"),
    [
        (0, "Paused"),
        (1, "Blowing"),
        (2, "Pulsing"),
        (99, None),
    ],
)
async def test_get_device_fan_state_name(
    auth: Auth, core_test_object: CoreTestObject, state: int, state_name: str
):
    """Test fan state names observed in the ThermoWorks app."""
    device = await _get_device_from_response(
        auth, core_test_object, GET_DEVICE_FAN_STATE_RESPONSES[state]
    )

    assert device.fan is not None
    assert device.fan.state_name == state_name


async def test_get_device_with_disconnected_fan(
    auth: Auth, core_test_object: CoreTestObject
):
    """Test parsing a fan accessory when it is present but disconnected."""
    device = await _get_device_from_response(
        auth, core_test_object, GET_DEVICE_WITH_DISCONNECTED_FAN_RESPONSE
    )

    assert device.fan is not None
    assert device.fan.connected is False
    assert device.fan.connection is False
    assert device.fan.fan_channel == "1"
    assert device.fan.set_temp is None
    assert device.fan.state is None
    assert device.fan.state_name is None


async def test_get_devices(
    client_session: ClientSession, client_test_object: ClientTestObject
) -> None:
    """Test that get_devices maps the response onto the existing Device model."""

    # Setup
    client_test_object.expect_get_devices(TEST_THERMOWORKS_API_KEY).respond_with_json(
        GET_DEVICES_API_RESPONSE
    )
    client = ThermoworksClient(
        client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
    )
    expected = GET_DEVICES_API_RESPONSE["devices"][0]

    # Act
    devices = await client.get_devices()

    # Assert
    assert len(devices) == 1
    device = devices[0]
    assert device.device_id == expected["id"]
    assert device.serial == expected["serial"]
    assert device.label == expected["label"]
    assert device.device_name == expected["model"]
    assert device.device_display_units == expected["displayUnits"]
    assert device.type == expected["type"]
    assert device.firmware == expected["firmware"]
    assert device.battery == expected["battery"]
    assert device.battery_state == expected["batteryState"]
    assert device.fan is None
    assert device.wifi_strength == expected["wifiSignal"]
    assert device.gateway_rssi is None
    # Without a gateway signal, this is a Wi-Fi device reporting its Wi-Fi signal
    assert device.signal_strength == expected["wifiSignal"]
    assert device.last_seen is not None
    assert iso_instant(device.last_seen) == expected["lastSeen"]
    assert device.transmit_interval_in_seconds == expected["transmitIntervalSeconds"]
    assert device.additional_properties == {
        "locationId": expected["locationId"],
        "nextExpectedConnection": expected["nextExpectedConnection"],
    }


@pytest.mark.parametrize(
    ("response", "state", "state_name"),
    [
        pytest.param(
            GET_DEVICES_API_BILLOWS_PAUSED_RESPONSE, FanState.PAUSED, "Paused", id="paused"
        ),
        pytest.param(
            GET_DEVICES_API_RFX_GATEWAY_RESPONSE, FanState.BLOWING, "Blowing", id="blowing"
        ),
        pytest.param(
            GET_DEVICES_API_BILLOWS_PULSING_RESPONSE, FanState.PULSING, "Pulsing", id="pulsing"
        ),
    ],
)
async def test_get_devices_with_billows(
    client_session: ClientSession,
    client_test_object: ClientTestObject,
    response: DevicesResponse,
    state: FanState,
    state_name: str,
) -> None:
    """Compare the existing integer states against named enum values."""

    # Setup
    client_test_object.expect_get_devices(TEST_THERMOWORKS_API_KEY).respond_with_json(response)
    client = ThermoworksClient(
        client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
    )

    expected = response["devices"][0]
    expected_fan = expected["fan"]
    assert expected_fan is not None

    # Act
    device = (await client.get_devices())[0]

    # Assert
    assert device.device_name == expected["model"]
    assert device.wifi_strength == expected["wifiSignal"]
    assert device.gateway_rssi == expected["gatewaySignal"]
    assert device.signal_strength == expected["wifiSignal"]
    assert device.fan is not None
    assert device.fan.connected is True
    assert device.fan.connection is True
    assert device.fan.fan_channel == expected_fan["channel"]
    assert device.fan.set_temp == expected_fan["setTemp"]
    assert device.fan.state == state
    assert isinstance(device.fan.state, int)
    assert not isinstance(device.fan.state, FanState)
    assert device.fan.state_name == state_name


@pytest.mark.parametrize(
    ("response", "state"),
    [
        pytest.param(
            GET_DEVICES_API_BILLOWS_DISCONNECTED_RESPONSE, FanState.PAUSED, id="paused"
        ),
        pytest.param(
            GET_DEVICES_API_BILLOWS_DISCONNECTED_BLOWING_RESPONSE,
            FanState.BLOWING,
            id="blowing",
        ),
        pytest.param(
            GET_DEVICES_API_BILLOWS_DISCONNECTED_PULSING_RESPONSE,
            FanState.PULSING,
            id="pulsing",
        ),
    ],
)
async def test_get_devices_disconnected_billows_retains_settings(
    client_session: ClientSession,
    client_test_object: ClientTestObject,
    response: DevicesResponse,
    state: FanState,
) -> None:
    """Retain the last reported state independently of the connection flag."""

    # Setup
    client_test_object.expect_get_devices(TEST_THERMOWORKS_API_KEY).respond_with_json(response)
    client = ThermoworksClient(
        client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
    )

    expected_fan = response["devices"][0]["fan"]
    assert expected_fan is not None

    # Act
    device = (await client.get_devices())[0]

    # Assert
    assert device.fan is not None
    assert device.fan.connected is False
    assert device.fan.connection is False
    assert device.fan.fan_channel == expected_fan["channel"]
    assert device.fan.set_temp == expected_fan["setTemp"]
    assert device.fan.state == state


@pytest.mark.parametrize(
    "response",
    [
        pytest.param(GET_DEVICES_API_BILLOWS_UNKNOWN_RESPONSE, id="unknown"),
        pytest.param(GET_DEVICES_API_BILLOWS_NULL_STATE_RESPONSE, id="null"),
    ],
)
async def test_get_devices_unrecognized_billows_state(
    client_session: ClientSession,
    client_test_object: ClientTestObject,
    response: DevicesResponse,
) -> None:
    """Unknown or absent states remain readable instead of rejecting a device."""

    # Setup
    client_test_object.expect_get_devices(TEST_THERMOWORKS_API_KEY).respond_with_json(response)
    client = ThermoworksClient(
        client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
    )
    expected_fan = response["devices"][0]["fan"]
    assert expected_fan is not None

    # Act
    device = (await client.get_devices())[0]

    # Assert
    assert device.fan is not None
    assert device.fan.state == expected_fan["state"]
    assert not isinstance(device.fan.state, FanState)
    assert device.fan.state_name is None


async def test_get_devices_rfx_meat_channels(
    client_session: ClientSession, client_test_object: ClientTestObject
) -> None:
    """Retain a meat probe's computed channel zero and all four physical channels."""

    # Setup
    client_test_object.expect_get_devices(TEST_THERMOWORKS_API_KEY).respond_with_json(
        GET_DEVICES_API_RFX_MEAT_RESPONSE
    )
    client = ThermoworksClient(
        client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
    )

    expected = GET_DEVICES_API_RFX_MEAT_RESPONSE["devices"][0]
    expected_channels = expected["channels"]

    # Act
    device = (await client.get_devices())[0]

    # Assert
    assert device.device_id == expected["id"]
    assert device.serial == expected["serial"]
    assert device.device_name == expected["model"]
    assert device.fan is None
    assert device.wifi_strength is None
    assert device.gateway_rssi == expected["gatewaySignal"]
    assert device.signal_strength == expected["gatewaySignal"]
    assert device.channels is not None
    assert [channel.number for channel in device.channels] == [
        str(channel["number"]) for channel in expected_channels
    ]
    assert [channel.type for channel in device.channels] == [
        channel["type"] for channel in expected_channels
    ]
    assert [channel.value for channel in device.channels] == [
        channel["value"] for channel in expected_channels
    ]
    assert [channel.units for channel in device.channels] == [
        channel["units"] for channel in expected_channels
    ]
    assert [
        iso_instant(channel.last_telemetry_saved) if channel.last_telemetry_saved else None
        for channel in device.channels
    ] == [channel["lastTelemetrySaved"] for channel in expected_channels]


async def test_get_devices_null_fields(
    client_session: ClientSession, client_test_object: ClientTestObject
) -> None:
    """Test that null and absent fields are left unset rather than failing the request."""

    # Setup
    client_test_object.expect_get_devices(TEST_THERMOWORKS_API_KEY).respond_with_json(
        GET_DEVICES_API_NULLS_RESPONSE
    )
    client = ThermoworksClient(
        client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
    )

    # Act
    device = (await client.get_devices())[0]

    # Assert
    assert device.serial is None
    assert device.last_seen is None
    assert device.channels is not None
    channel = device.channels[0]
    assert channel.number is None
    assert channel.id == GET_DEVICES_API_NULLS_RESPONSE["devices"][0]["channels"][0]["id"]
    assert channel.alarm_high is None
    assert channel.alarm_low is None
    assert channel.minimum is None
    assert channel.maximum is None
    assert channel.last_telemetry_saved is None
