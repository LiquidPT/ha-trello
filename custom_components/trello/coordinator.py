"""Data update coordinator for the Trello integration."""
from __future__ import annotations

from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
from trello import Board as TrelloBoard
from trello import Card as TrelloCard
from trello import List as TrelloList
from trello import TrelloClient
from trello.batch.board import Board as BatchBoard

from .const import LOGGER, Board, Card, List


class _GetListsWithCovers(BatchBoard.GetLists):
    """Fetch Trello lists with cover image previews for their cards."""

    def path(self) -> str:
        """Include image preview data for card covers."""
        return f"{super().path()}&card_attachments=cover"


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
        """Fetch data for all sensors as a batch."""
        batch_requests = []
        for board_id in self.board_ids:
            batch_requests.append(BatchBoard.GetBoard(board_id, ["name"]))
            batch_requests.append(
                _GetListsWithCovers(
                    board_id,
                    ["name"],
                    "open",
                    [
                        "id",
                        "name",
                        "desc",
                        "due",
                        "dueComplete",
                        "labels",
                    ],
                )
            )
        LOGGER.debug("Fetching boards lists")
        batch_responses = self.client.fetch_batch(batch_requests)

        return _get_boards(batch_responses, self.board_ids)

    async def _async_update_data(self) -> dict[str, Board]:
        """Send request to the executor."""
        return await self.hass.async_add_executor_job(self._update)


def _get_boards(batch_response: list[dict], board_ids: list[str]) -> dict[str, Board]:
    board_id_boards: dict[str, Board] = {}
    for i, batch_response_pair in enumerate(
        zip(batch_response[::2], batch_response[1::2])
    ):
        board_response = batch_response_pair[0]
        list_response = batch_response_pair[1]
        if board_response.success and list_response.success:
            board = board_response.payload
            lists = list_response.payload
            board_id_boards[board.id] = _get_board(board, lists)
        else:
            LOGGER.error(
                "Unable to fetch lists for board with ID '%s': %s",
                board_ids[i],
                (board_response if not board_response.success else list_response).payload.message,
            )
            board_id_boards[board_ids[i]] = Board(board_ids[i], "", {})
            continue

    return board_id_boards


def _get_board(board: TrelloBoard, lists: list[TrelloList]) -> Board:
    return Board(
        board.id,
        board.name,
        {
            list_.id: List(
                list_.id,
                list_.name,
                len(list_.cards),
                [
                    Card(
                        card.id,
                        card.name,
                        card.desc,
                        dt_util.parse_datetime(card.due) if card.due else None,
                        bool(card.is_due_complete),
                        _get_cover_image_url(card),
                        [label.name for label in card.labels],
                    )
                    for card in list_.cards
                ],
            )
            for list_ in lists
        },
    )


def _get_cover_image_url(card: TrelloCard) -> str | None:
    """Return the URL of the attachment used as the card cover, if any."""
    card_data = card._json_obj
    cover = card_data.get("cover") or {}
    scaled_images = cover.get("scaled") or []
    if scaled_images:
        image = max(scaled_images, key=lambda item: item.get("width", 0))
        return image.get("url")

    attachment_id = cover.get("idAttachment")
    return next(
        (
            attachment["url"]
            for attachment in card_data.get("attachments", [])
            if attachment.get("id") == attachment_id and attachment.get("url")
        ),
        None,
    )
