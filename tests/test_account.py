"""Test suite for ThermoWorks accounts."""

from aiohttp import ClientSession

from tests.client_test_object import ClientTestObject
from tests.client_test_data import GET_ME_RESPONSE, TEST_THERMOWORKS_API_KEY
from thermoworks_cloud import ThermoworksClient


async def test_get_me(
    client_session: ClientSession, client_test_object: ClientTestObject
) -> None:
    """Test that get_me returns the account described by the response."""

    # Setup
    client_test_object.expect_get_me(TEST_THERMOWORKS_API_KEY).respond_with_json(
        GET_ME_RESPONSE
    )
    client = ThermoworksClient(
        client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
    )

    # Act
    account = await client.get_me()

    # Assert
    assert account.account_id == GET_ME_RESPONSE["accountId"]
    assert account.api_key is not None
    assert account.api_key.id == GET_ME_RESPONSE["apiKey"]["id"]
    assert account.api_key.name == GET_ME_RESPONSE["apiKey"]["name"]
    assert account.api_key.scopes == GET_ME_RESPONSE["apiKey"]["scopes"]
    assert account.api_key.device_ids == GET_ME_RESPONSE["apiKey"]["deviceIds"]
    assert account.plan is not None
    assert account.plan.id == GET_ME_RESPONSE["plan"]["id"]
    assert account.plan.api_tier == GET_ME_RESPONSE["plan"]["apiTier"]
    assert account.rate_limit is not None
    assert account.rate_limit.per_minute == GET_ME_RESPONSE["rateLimit"]["perMinute"]
    assert account.rate_limit.per_day == GET_ME_RESPONSE["rateLimit"]["perDay"]
    assert account.recommended_poll_seconds == GET_ME_RESPONSE["recommendedPollSeconds"]


async def test_get_me_empty_response(
    client_session: ClientSession, client_test_object: ClientTestObject
) -> None:
    """Test that get_me handles a response without any of the optional fields."""

    # Setup
    client_test_object.expect_get_me(TEST_THERMOWORKS_API_KEY).respond_with_json({})
    client = ThermoworksClient(
        client_session, TEST_THERMOWORKS_API_KEY, client_test_object.base_url
    )

    # Act
    account = await client.get_me()

    # Assert
    assert account.account_id is None
    assert account.api_key is None
    assert account.plan is None
    assert account.rate_limit is None
