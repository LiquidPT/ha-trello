"""Constants for the trello integration."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import logging
from typing import Final

DOMAIN: Final = "trello"

LOGGER = logging.getLogger(__package__)

CONF_USER_ID = "user_id"
CONF_USER_EMAIL = "user_email"
CONF_BOARD_IDS = "board_ids"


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
    card_count: int
    cards: list[Card]


@dataclass
class Card:
    """A Trello card."""

    id: str
    name: str
    description: str
    due: datetime | None
    completed: bool
    image_url: str | None
    labels: list[str]
