"""Constants for the trello integration."""
from __future__ import annotations

from dataclasses import dataclass
import logging
from typing import Final, TypedDict

DOMAIN: Final = "trello"

LOGGER = logging.getLogger(__package__)

CONF_USER_ID = "user_id"
CONF_USER_EMAIL = "user_email"
CONF_BOARD_IDS = "board_ids"


class CardLabel(TypedDict):
    """A label assigned to a Trello card."""

    name: str
    color: str | None


class Card(TypedDict):
    """Card details exposed as sensor attributes."""

    title: str
    cover_image: str | None
    labels: list[CardLabel]
    start: str | None
    due: str | None
    last_activity: str | None


@dataclass
class Board:
    """A Trello board."""

    id: str
    name: str
    lists: dict[str, List]


@dataclass
class List:
    """A Trello list."""

    id: str
    name: str
    cards: list[Card]
