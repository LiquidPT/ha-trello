"""Data update coordinator for the Trello integration."""
from __future__ import annotations

from datetime import timedelta
from typing import NotRequired, TypedDict

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from trello import ResourceUnavailable, TrelloClient

from .const import LOGGER, Board, Card, CardLabel, List


class _Preview(TypedDict):
    url: str
    width: int


class _Cover(TypedDict, total=False):
    url: str | None
    scaled: list[_Preview] | None


class _TrelloCard(TypedDict):
    idList: str
    name: str
    cover: NotRequired[_Cover | None]
    labels: NotRequired[list[CardLabel]]
    start: NotRequired[str | None]
    due: NotRequired[str | None]
    dateLastActivity: NotRequired[str | None]


class _TrelloList(TypedDict):
    id: str
    name: str


class _TrelloBoard(TypedDict):
    id: str
    name: str
    lists: list[_TrelloList]
    cards: list[_TrelloCard]


class TrelloDataUpdateCoordinator(DataUpdateCoordinator[dict[str, Board]]):
    """Data update coordinator for the Trello integration."""

    config_entry: ConfigEntry

    def __init__(
        self, hass: HomeAssistant, trello_client: TrelloClient, board_ids: list[str]
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass=hass,
            logger=LOGGER,
            name="trello",
            update_interval=timedelta(seconds=60),
        )
        self.client = trello_client
        self.board_ids = board_ids

    def _update(self) -> dict[str, Board]:
        """Fetch lists and cards together for each board."""
        boards: dict[str, Board] = {}
        for board_id in self.board_ids:
            try:
                board: _TrelloBoard = self.client.fetch_json(
                    f"/boards/{board_id}",
                    query_params={
                        "fields": "id,name",
                        "lists": "open",
                        "list_fields": "id,name",
                        "cards": "open",
                        "card_fields": "idList,name,cover,labels,start,due,dateLastActivity",
                    },
                )
            except ResourceUnavailable:
                LOGGER.error("Unable to fetch lists and cards for board '%s'", board_id)
                boards[board_id] = Board(board_id, "", {})
            else:
                boards[board_id] = _get_board(board)
        return boards

    async def _async_update_data(self) -> dict[str, Board]:
        """Send request to the executor."""
        return await self.hass.async_add_executor_job(self._update)


def _get_board(board: _TrelloBoard) -> Board:
    lists = {
        item["id"]: List(item["id"], item["name"], []) for item in board["lists"]
    }
    for card in board["cards"]:
        if (card_list := lists.get(card["idList"])) is not None:
            card_list.cards.append(_get_card(card))
    return Board(board["id"], board["name"], lists)


def _get_card(card: _TrelloCard) -> Card:
    cover: _Cover = card.get("cover") or {}
    previews = cover.get("scaled") or []
    cover_image = cover.get("url")
    if not cover_image and previews:
        cover_image = max(previews, key=lambda preview: preview["width"])["url"]
    return {
        "title": card["name"],
        "cover_image": cover_image,
        "labels": [
            {"name": label["name"], "color": label["color"]}
            for label in card.get("labels", [])
        ],
        "start": card.get("start"),
        "due": card.get("due"),
        "last_activity": card.get("dateLastActivity"),
    }
