"""Test suite for rate-limit metadata exposed by the ThermoWorks client."""

from aiohttp import ClientSession
import pytest

from tests.client_test_object import ClientTestObject
from tests.client_test_data import (
    GET_DEVICES_API_RESPONSE,
    GET_ME_RESPONSE,
    INVALID_RATE_LIMIT_HEADERS,
    RATE_LIMIT_HEADERS,
    TEST_ETAG,
    TEST_THERMOWORKS_API_KEY,
    UPDATED_RATE_LIMIT_HEADERS,
)
from thermoworks_cloud import RateLimitError, ThermoworksClient


@pytest.mark.parametrize(
    ("method_name", "response"),
    [
        pytest.param("get_me", GET_ME_RESPONSE, id="account"),
        pytest.param("get_devices", GET_DEVICES_API_RESPONSE, id="devices"),
        pytest.param("get_devices_raw", GET_DEVICES_API_RESPONSE, id="raw-devices"),
    ],
)
async def test_rate_limit_headers_from_each_endpoint(
    client_session: ClientSession,
    client_test_object: ClientTestObject,
    method_name: str,
    response: dict,
) -> None:
    """Every client entry point exposes rate-limit headers regardless of their case."""

    # Setup
    expect_request = client_test_object.expect_get_devices
    if method_name == "get_me":
        expect_request = client_test_object.expect_get_me
    expect_request(TEST_THERMOWORKS_API_KEY).respond_with_json(
        response,
        headers={name.lower(): value for name, value in RATE_LIMIT_HEADERS.items()},
    )
    client = ThermoworksClient(
        client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
    )

    # Act
    await getattr(client, method_name)()

    # Assert
    assert client.rate_limit_status is not None
    assert client.rate_limit_status.limit == int(RATE_LIMIT_HEADERS["X-RateLimit-Limit"])
    assert client.rate_limit_status.remaining == int(
        RATE_LIMIT_HEADERS["X-RateLimit-Remaining"]
    )
    assert client.rate_limit_status.reset == int(RATE_LIMIT_HEADERS["X-RateLimit-Reset"])


@pytest.mark.parametrize("header_name", RATE_LIMIT_HEADERS)
@pytest.mark.parametrize(
    "invalid_headers",
    [
        pytest.param({}, id="missing"),
        pytest.param(INVALID_RATE_LIMIT_HEADERS, id="malformed"),
    ],
)
async def test_rate_limit_status_replaces_previous_headers(
    client_session: ClientSession,
    client_test_object: ClientTestObject,
    invalid_headers: dict[str, str],
    header_name: str,
) -> None:
    """Unavailable headers clear old values without preventing device reads."""

    # Setup
    # Keep the other headers valid so each required field is checked independently.
    headers = dict(RATE_LIMIT_HEADERS)
    if header_name in invalid_headers:
        headers[header_name] = invalid_headers[header_name]
    else:
        del headers[header_name]
    client_test_object.expect_get_devices(TEST_THERMOWORKS_API_KEY).respond_with_json(
        GET_DEVICES_API_RESPONSE, headers=RATE_LIMIT_HEADERS
    )
    client_test_object.expect_get_devices(TEST_THERMOWORKS_API_KEY).respond_with_json(
        GET_DEVICES_API_RESPONSE, headers=headers
    )
    client = ThermoworksClient(
        client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
    )
    assert client.rate_limit_status is None
    previous_devices = await client.get_devices()
    previous_status = client.rate_limit_status
    assert previous_status is not None

    # Act
    devices = await client.get_devices()

    # Assert
    assert devices == previous_devices
    assert client.rate_limit_status is None
    # A saved snapshot continues to describe its original response.
    assert previous_status.remaining == int(RATE_LIMIT_HEADERS["X-RateLimit-Remaining"])


async def test_rate_limit_status_updates_on_not_modified(
    client_session: ClientSession, client_test_object: ClientTestObject
) -> None:
    """A cached response still updates rate-limit metadata."""

    # Setup
    client_test_object.expect_get_devices(TEST_THERMOWORKS_API_KEY).respond_with_json(
        GET_DEVICES_API_RESPONSE, headers={"ETag": TEST_ETAG, **RATE_LIMIT_HEADERS}
    )
    client_test_object.expect_get_devices(
        TEST_THERMOWORKS_API_KEY, etag=TEST_ETAG
    ).respond_with_data(status=304, headers=UPDATED_RATE_LIMIT_HEADERS)
    client = ThermoworksClient(
        client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
    )
    await client.get_devices()

    # Act
    await client.get_devices()

    # Assert
    assert client.rate_limit_status is not None
    assert client.rate_limit_status.remaining == int(
        UPDATED_RATE_LIMIT_HEADERS["X-RateLimit-Remaining"]
    )
    assert client.rate_limit_status.reset == int(
        UPDATED_RATE_LIMIT_HEADERS["X-RateLimit-Reset"]
    )


async def test_rate_limit_status_available_when_rate_limited(
    client_session: ClientSession, client_test_object: ClientTestObject
) -> None:
    """Rate-limit metadata remains available after a 429 raises RateLimitError."""

    # Setup
    client_test_object.expect_get_devices(TEST_THERMOWORKS_API_KEY).respond_with_data(
        status=429, headers=UPDATED_RATE_LIMIT_HEADERS
    )
    client = ThermoworksClient(
        client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
    )

    # Act
    with pytest.raises(RateLimitError):
        await client.get_devices()

    # Assert
    assert client.rate_limit_status is not None
    assert client.rate_limit_status.remaining == int(
        UPDATED_RATE_LIMIT_HEADERS["X-RateLimit-Remaining"]
    )
    assert client.rate_limit_status.reset == int(
        UPDATED_RATE_LIMIT_HEADERS["X-RateLimit-Reset"]
    )
