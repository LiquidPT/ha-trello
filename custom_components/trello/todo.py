"""Read-only to-do lists backed by Trello lists."""
from __future__ import annotations

from homeassistant.components.todo import TodoItem, TodoItemStatus, TodoListEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, Board, Card, List
from .coordinator import TrelloDataUpdateCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up a to-do entity for each discovered Trello list."""
    coordinator: TrelloDataUpdateCoordinator = hass.data[DOMAIN][config_entry.entry_id]
    known_lists: set[str] = set()

    @callback
    def async_discover_lists() -> None:
        entities = []
        for board in coordinator.data.values():
            for list_ in board.lists.values():
                if list_.id not in known_lists:
                    known_lists.add(list_.id)
                    entities.append(TrelloTodoList(board, list_, coordinator))
        if entities:
            async_add_entities(entities)

    config_entry.async_on_unload(coordinator.async_add_listener(async_discover_lists))
    async_discover_lists()


class TrelloTodoList(CoordinatorEntity[TrelloDataUpdateCoordinator], TodoListEntity):
    """A read-only to-do list for a Trello list."""

    _attr_has_entity_name = True

    def __init__(
        self, board: Board, list_: List, coordinator: TrelloDataUpdateCoordinator
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self.board_id = board.id
        self.list_id = list_.id
        self._attr_unique_id = f"list_{list_.id}".lower()
        self._attr_name = list_.name
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, board.id)},
            name=board.name,
            entry_type=DeviceEntryType.SERVICE,
            manufacturer="Trello",
            model="Board",
        )

    @property
    def available(self) -> bool:
        """Return whether the list is available."""
        board = self.coordinator.data.get(self.board_id)
        return super().available and board is not None and self.list_id in board.lists

    @property
    def todo_items(self) -> list[TodoItem] | None:
        """Return cards as to-do items."""
        if not self.available:
            return None
        cards = self.coordinator.data[self.board_id].lists[self.list_id].cards
        return [
            TodoItem(
                uid=card.id,
                summary=card.name,
                description=_format_card_description(card),
                due=card.due,
                status=(
                    TodoItemStatus.COMPLETED
                    if card.completed
                    else TodoItemStatus.NEEDS_ACTION
                ),
            )
            for card in cards
        ]

    @callback
    def _handle_coordinator_update(self) -> None:
        """Update the list name and notify Home Assistant."""
        if self.available:
            self._attr_name = self.coordinator.data[self.board_id].lists[self.list_id].name
        super()._handle_coordinator_update()


def _format_card_description(card: Card) -> str:
    """Include Trello image and labels in a structured description section."""
    metadata = []
    if card.image_url:
        metadata.append(f"Image: {card.image_url}")
    if card.labels:
        metadata.append(f"Labels: {', '.join(card.labels)}")
    if not metadata:
        return card.description

    return "\n\n".join(
        part
        for part in (
            card.description,
            "Trello metadata:\n" + "\n".join(metadata),
        )
        if part
    )
