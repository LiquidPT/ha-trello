"""Tests for Trello to-do lists."""
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from custom_components.trello.const import DOMAIN
from custom_components.trello.coordinator import TrelloDataUpdateCoordinator
from homeassistant.components.todo import TodoItemStatus
from homeassistant.core import HomeAssistant

from .conftest import ComponentSetup, mock_fetch_json


async def test_batch_requests_card_fields(hass: HomeAssistant) -> None:
    """Request the fields needed to populate to-do items."""
    client = Mock()
    client.fetch_batch.return_value = []
    coordinator = TrelloDataUpdateCoordinator(hass, client, ["board"])
    coordinator._update()
    requests = client.fetch_batch.call_args.args[0]
    query = parse_qs(urlsplit(requests[1].path()).query)
    assert query["cards"] == ["open"]
    assert query["card_attachments"] == ["cover"]
    assert set(query["card_fields"][0].split(",")) == {
        "id",
        "name",
        "desc",
        "due",
        "dueComplete",
        "labels",
    }


async def test_todo_items(hass: HomeAssistant, setup_integration: ComponentSetup) -> None:
    """Expose open cards and their completion state without write features."""
    await setup_integration()

    assert len(hass.states.async_all("todo")) == 3
    state = hass.states.get("todo.goals_to_do")
    assert state.state == "1"
    assert state.attributes.get("supported_features", 0) == 0
    assert hass.states.get("todo.goals_done").state == "0"

    result = await hass.services.async_call(
        "todo",
        "get_items",
        {"entity_id": "todo.goals_to_do"},
        blocking=True,
        return_response=True,
    )
    assert result["todo.goals_to_do"]["items"] == [
        {
            "uid": "e091455385887f18fee685ab",
            "summary": "First task",
            "description": (
                "Task details\n\nTrello metadata:\n"
                "Image: https://example.com/card-cover.jpg\n"
                "Labels: Urgent, Design"
            ),
            "due": "2026-03-05T12:00:00+00:00",
            "status": TodoItemStatus.NEEDS_ACTION,
        },
        {
            "uid": "a48b45008848cc7998b4f3e0",
            "summary": "Finished task",
            "description": "",
            "status": TodoItemStatus.COMPLETED,
        },
    ]


async def test_todo_refresh_and_discovery(
    hass: HomeAssistant, setup_integration: ComponentSetup
) -> None:
    """Refresh cards, discover new lists, and handle failed boards."""
    await setup_integration()
    coordinator = next(iter(hass.data[DOMAIN].values()))
    updated = mock_fetch_json("update_batch_with_error.json")
    updated[2] = mock_fetch_json("batch.json")[2]
    updated[1]["200"][0]["name"] = "Renamed"
    updated[1]["200"][0]["cards"][0]["dueComplete"] = True
    updated[1]["200"].append(
        {
            "id": "new-list",
            "name": "New list",
            "cards": [{"id": "new-card", "name": "New task"}],
        }
    )

    with patch(
        "custom_components.trello.TrelloClient.fetch_json", return_value=updated
    ):
        await coordinator.async_refresh()
        await hass.async_block_till_done()

    assert hass.states.get("todo.ideas_planned").state == "unavailable"
    assert hass.states.get("todo.goals_to_do").attributes["friendly_name"] == "Goals Renamed"
    assert hass.states.get("todo.goals_to_do").state == "0"
    assert hass.states.get("todo.goals_done").state == "1"
    assert hass.states.get("todo.goals_new_list").state == "1"

    with patch(
        "custom_components.trello.TrelloClient.fetch_json",
        return_value=mock_fetch_json("batch.json"),
    ):
        await coordinator.async_refresh()
        await hass.async_block_till_done()
    assert hass.states.get("todo.ideas_planned").state == "1"
    assert hass.states.get("todo.goals_new_list").state == "unavailable"
    assert len(hass.states.async_all("todo")) == 4
