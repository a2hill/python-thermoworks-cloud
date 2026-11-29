"""Test suite for ThermoworksClient HTTP behavior.

Account, device and channel parsing are covered by their respective model suites.
"""

from aiohttp import ClientSession
import pytest

from tests.client_test_object import ClientTestObject
from tests.client_test_data import (
    ERROR_RESPONSE,
    GET_DEVICES_API_RESPONSE,
    GET_DEVICES_API_RFX_GATEWAY_RESPONSE,
    GET_ME_RESPONSE,
    INVALID_RATE_LIMIT_HEADERS,
    RATE_LIMIT_HEADERS,
    TEST_ETAG,
    TEST_REFRESHED_ETAG,
    TEST_THERMOWORKS_API_KEY,
    UPDATED_RATE_LIMIT_HEADERS,
)
from thermoworks_cloud import ApiAuthenticationError, RateLimitError, ThermoworksClient


class TestClient:
    """Test class for ThermoworksClient functionality."""

    async def test_get_devices_not_modified_returns_previous_devices(
        self, client_session: ClientSession, client_test_object: ClientTestObject
    ) -> None:
        """Test that a 304 response to the previous ETag returns the previous devices."""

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
        previous_devices = await client.get_devices()

        # Act
        devices = await client.get_devices()

        # Assert
        assert devices == previous_devices
        assert client.rate_limit_status is not None
        assert client.rate_limit_status.remaining == int(
            UPDATED_RATE_LIMIT_HEADERS["X-RateLimit-Remaining"]
        )
        assert client.rate_limit_status.reset == int(
            UPDATED_RATE_LIMIT_HEADERS["X-RateLimit-Reset"]
        )

    async def test_get_devices_sends_latest_etag(
        self, client_session: ClientSession, client_test_object: ClientTestObject
    ) -> None:
        """Test that a changed response replaces the devices and the ETag sent next."""

        # Setup
        client_test_object.expect_get_devices(TEST_THERMOWORKS_API_KEY).respond_with_json(
            GET_DEVICES_API_RESPONSE, headers={"ETag": TEST_ETAG}
        )
        client_test_object.expect_get_devices(
            TEST_THERMOWORKS_API_KEY, etag=TEST_ETAG
        ).respond_with_json(
            GET_DEVICES_API_RFX_GATEWAY_RESPONSE, headers={"ETag": TEST_REFRESHED_ETAG}
        )
        client_test_object.expect_get_devices(
            TEST_THERMOWORKS_API_KEY, etag=TEST_REFRESHED_ETAG
        ).respond_with_data(status=304)
        client = ThermoworksClient(
            client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
        )
        await client.get_devices()
        refreshed_devices = await client.get_devices()

        # Act
        devices = await client.get_devices()

        # Assert
        assert devices == refreshed_devices
        assert [device.device_id for device in devices] == [
            device["id"] for device in GET_DEVICES_API_RFX_GATEWAY_RESPONSE["devices"]
        ]

    @pytest.mark.parametrize("status", [401, 403])
    async def test_get_me_rejected_key_throws(
        self, client_session: ClientSession, client_test_object: ClientTestObject, status: int
    ) -> None:
        """Test that get_me raises ApiAuthenticationError when the key is rejected."""

        # Setup
        client_test_object.expect_get_me(TEST_THERMOWORKS_API_KEY).respond_with_json(
            ERROR_RESPONSE, status=status
        )
        client = ThermoworksClient(
            client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
        )

        # Act
        with pytest.raises(ApiAuthenticationError):
            await client.get_me()

    @pytest.mark.parametrize("status", [401, 403])
    async def test_get_devices_rejected_key_throws(
        self, client_session: ClientSession, client_test_object: ClientTestObject, status: int
    ) -> None:
        """Test that get_devices raises ApiAuthenticationError when the key is rejected."""

        # Setup
        client_test_object.expect_get_devices(TEST_THERMOWORKS_API_KEY).respond_with_json(
            ERROR_RESPONSE, status=status
        )
        client = ThermoworksClient(
            client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
        )

        # Act
        with pytest.raises(ApiAuthenticationError):
            await client.get_devices()

    async def test_get_devices_rate_limited_throws(
        self, client_session: ClientSession, client_test_object: ClientTestObject
    ) -> None:
        """Test that the wait requested by a 429 response is available to the caller."""

        # Setup
        client_test_object.expect_get_devices(TEST_THERMOWORKS_API_KEY).respond_with_data(
            status=429, headers={"Retry-After": "12", **UPDATED_RATE_LIMIT_HEADERS}
        )
        client = ThermoworksClient(
            client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
        )

        # Act
        with pytest.raises(RateLimitError) as error:
            await client.get_devices()

        # Assert
        assert error.value.retry_after == 12
        assert client.rate_limit_status is not None
        assert client.rate_limit_status.remaining == int(
            UPDATED_RATE_LIMIT_HEADERS["X-RateLimit-Remaining"]
        )
        assert client.rate_limit_status.reset == int(
            UPDATED_RATE_LIMIT_HEADERS["X-RateLimit-Reset"]
        )

    @pytest.mark.parametrize("status", [400, 404, 500])
    async def test_get_me_error_throws(
        self, client_session: ClientSession, client_test_object: ClientTestObject, status: int
    ) -> None:
        """Test that get_me raises a RuntimeError for any other failed response."""

        # Setup
        client_test_object.expect_get_me(TEST_THERMOWORKS_API_KEY).respond_with_data(
            status=status, response_data=b"Error"
        )
        client = ThermoworksClient(
            client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
        )

        # Act
        with pytest.raises(RuntimeError):
            await client.get_me()

    @pytest.mark.parametrize("status", [400, 404, 500])
    async def test_get_devices_error_throws(
        self, client_session: ClientSession, client_test_object: ClientTestObject, status: int
    ) -> None:
        """Test that get_devices raises a RuntimeError for any other failed response."""

        # Setup
        client_test_object.expect_get_devices(TEST_THERMOWORKS_API_KEY).respond_with_data(
            status=status, response_data=b"Error"
        )
        client = ThermoworksClient(
            client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
        )

        # Act
        with pytest.raises(RuntimeError):
            await client.get_devices()

    async def test_get_devices_raw(
        self, client_session: ClientSession, client_test_object: ClientTestObject
    ) -> None:
        """Test that get_devices_raw returns the response without parsing it."""

        # Setup
        client_test_object.expect_get_devices(TEST_THERMOWORKS_API_KEY).respond_with_json(
            GET_DEVICES_API_RESPONSE
        )
        client = ThermoworksClient(
            client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
        )

        # Act
        response = await client.get_devices_raw()

        # Assert
        assert response == GET_DEVICES_API_RESPONSE

    @pytest.mark.parametrize(
        ("method_name", "response"),
        [
            pytest.param("get_me", GET_ME_RESPONSE, id="account"),
            pytest.param("get_devices", GET_DEVICES_API_RESPONSE, id="devices"),
            pytest.param("get_devices_raw", GET_DEVICES_API_RESPONSE, id="raw-devices"),
        ],
    )
    async def test_rate_limit_headers_from_each_endpoint(
        self,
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
        self,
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

    async def test_get_devices_raw_error_throws(
        self, client_session: ClientSession, client_test_object: ClientTestObject
    ) -> None:
        """Test that get_devices_raw raises a RuntimeError for a failed response."""

        # Setup
        client_test_object.expect_get_devices(TEST_THERMOWORKS_API_KEY).respond_with_data(
            status=500, response_data=b"Error"
        )
        client = ThermoworksClient(
            client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
        )

        # Act
        with pytest.raises(RuntimeError):
            await client.get_devices_raw()
