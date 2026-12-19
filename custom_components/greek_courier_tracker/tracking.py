"""Helpers for reading and changing the tracking numbers of a config entry."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import (
    CONF_AUTO_REMOVE_DELIVERED,
    CONF_NO_MOVEMENT_DAYS,
    CONF_LEGACY_SCAN_INTERVAL_HOURS,
    CONF_SCAN_INTERVAL,
    CONF_TODO_LIST,
    CONF_TRACKING_NUMBERS,
    DEFAULT_AUTO_REMOVE_DELIVERED,
    DEFAULT_NO_MOVEMENT_DAYS,
    DEFAULT_SCAN_INTERVAL,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    CourierType,
)
from .couriers import couriers_by_format
from .couriers.base import TrackingResult

GREEK = re.compile(r"[\u0370-\u03FF\u1F00-\u1FFF]")

# No courier has longer numbers (ELTA: 13), so longer text has a name in it
LONGEST_GROUPED_NUMBER = 13

# Greek for the English statuses the couriers report themselves
STATUS_TEXT_EL = {
    "Not Found": "Δεν βρέθηκε ακόμα",
    "Error": "Σφάλμα",
    "Unknown": "Άγνωστη κατάσταση",
    "Delivered": "Παραδόθηκε",
    "Delivered - Tracking Stopped": "Παραδόθηκε - Τέλος παρακολούθησης",
    "In Transit": "Σε μεταφορά",
    "Picked Up": "Παραλήφθηκε",
    "Shipment Created": "Δημιουργήθηκε",
    "New Order": "Νέα παραγγελία",
    "In Depot": "Στην αποθήκη",
    "At Destination Locker": "Στο locker προορισμού",
    "Accepted at Locker": "Παραλήφθηκε στο locker",
    "Expired": "Έληξε",
    "Returned": "Επιστράφηκε",
    "New Shipment": "Νέα αποστολή",
    "Out for Delivery": "Προς παράδοση",
    "Returning to Sender": "Επιστρέφει στον αποστολέα",
    "Cancelled": "Ακυρώθηκε",
    "Awaiting Courier Collection": "Αναμονή παραλαβής από τον courier",
}


# What went wrong (TrackingResult.problem), for notifications
PROBLEM_TEXT = {
    "en": {
        "attempt_failed": "Delivery attempt failed",
        "rerouted": "Delivery changed",
        "held": "On hold",
        "returning": "Returning to sender",
        "returned": "Returned to sender",
        "cancelled": "Cancelled",
        "expired": "Not collected in time",
    },
    "el": {
        "attempt_failed": "Αποτυχημένη απόπειρα παράδοσης",
        "rerouted": "Αλλαγή παράδοσης",
        "held": "Σε αναμονή",
        "returning": "Επιστρέφει στον αποστολέα",
        "returned": "Επιστράφηκε στον αποστολέα",
        "cancelled": "Ακυρώθηκε",
        "expired": "Δεν παραλήφθηκε εγκαίρως",
    },
}


def problem_text(problem: str | None, language: str | None) -> str | None:
    """Return a problem in Greek for a Greek Home Assistant, else in English."""
    if not problem:
        return None
    lang = "el" if (language if isinstance(language, str) else "").lower().startswith("el") else "en"
    return PROBLEM_TEXT[lang].get(problem, problem)


class TrackingNumberExistsError(ValueError):
    """Raised when adding a tracking number that is already tracked."""


class TrackingNumberNotFoundError(ValueError):
    """Raised when removing a tracking number that is not tracked."""


def sensor_unique_id(entry_id: str, tracking_number: str) -> str:
    """Return the unique ID of the sensor of a tracking number."""
    return f"{entry_id}_{tracking_number}"


def todo_unique_id(entry_id: str) -> str:
    """Return the unique ID of the to-do list."""
    return f"{entry_id}_shipments"


def normalize_tracking_number(tracking_number: str) -> str:
    """Normalize a tracking number (strip spaces, uppercase)."""
    return re.sub(r"\s+", "", tracking_number or "").upper()


def parse_tracking_input(text: str) -> tuple[str, str | None]:
    """Split free text like "SE123456789GR Shoes" or "SE123456789GR: Shoes".

    The number may be written in groups ("SE 123 456 789 GR Shoes").
    Returns the normalized tracking number and the optional name.
    """
    text = (text or "").strip()
    end = _tracking_number_end(text)
    name = re.sub(r"^\s*:?\s*", "", text[end:])
    return normalize_tracking_number(text[:end]), name or None


def _tracking_number_end(text: str) -> int:
    """Return where the tracking number at the start of a text ends.

    It is the first word, unless that has no known number format and gets one
    together with the words after it. Of several such numbers the longest counts:
    "123 4567 890" has 10 digits, not the 7 it starts with.
    """
    words = list(re.finditer(r"\S+", text.partition(":")[0]))
    if not words:
        return 0
    end = words[0].end()
    if couriers_by_format(words[0].group()):
        return end
    for word in words[1:]:
        number = normalize_tracking_number(text[:word.end()])
        if len(number) > LONGEST_GROUPED_NUMBER:
            break
        # Any 13 letters and digits look like a Skroutz number, so a name would too
        if any(courier != CourierType.SKROUTZ for courier in couriers_by_format(number)):
            end = word.end()
    return end


def get_tracking_data(entry: ConfigEntry) -> list[dict[str, Any]]:
    """Return a copy of the tracking items of an entry (options first, then data)."""
    if entry.options and CONF_TRACKING_NUMBERS in entry.options:
        raw = entry.options.get(CONF_TRACKING_NUMBERS) or []
    else:
        raw = entry.data.get(CONF_TRACKING_NUMBERS) or []

    items = []
    for item in raw:
        if isinstance(item, str):
            item = {"tracking_number": item, "name": item}
        items.append({
            "tracking_number": item.get("tracking_number", ""),
            "name": item.get("name") or item.get("tracking_number", ""),
            "stop_tracking_delivered": item.get("stop_tracking_delivered", False),
            "courier": item.get("courier") or CourierType.AUTO,
            "owner": item.get("owner"),
        })
    return items


def get_auto_remove_days(entry: ConfigEntry) -> int:
    """Days after delivery when a shipment is removed (0 keeps it)."""
    return int((entry.options or {}).get(CONF_AUTO_REMOVE_DELIVERED, DEFAULT_AUTO_REMOVE_DELIVERED))


def get_no_movement_days(entry: ConfigEntry) -> int:
    """Days without a new event before a notice (0: no notice)."""
    return int((entry.options or {}).get(CONF_NO_MOVEMENT_DAYS, DEFAULT_NO_MOVEMENT_DAYS))


def get_todo_list(entry: ConfigEntry) -> bool:
    """Whether the shipments are also a to-do list (options first, then data).

    New entries store the setting when they are created. Entries without it come
    from older versions, which always had the list, so they keep it.
    """
    for source in (entry.options or {}, entry.data):
        if CONF_TODO_LIST in source:
            return bool(source[CONF_TODO_LIST])
    return True


# The couriers give local (Greek) times
ATHENS = ZoneInfo("Europe/Athens")
EVENT_DATE_FORMATS = ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y")


def last_movement(result: TrackingResult) -> datetime | None:
    """When the latest event happened, if its date can be read."""
    latest = result.latest_event
    if latest is None or not latest.date:
        return None
    for fmt in EVENT_DATE_FORMATS:
        try:
            moment = datetime.strptime(latest.date.strip(), fmt)
            break
        except ValueError:
            continue
    else:
        return None
    match = re.match(r"^\s*(\d{1,2}):(\d{2})", latest.time or "")
    if match:
        moment = moment.replace(hour=int(match.group(1)), minute=int(match.group(2)))
    return moment.replace(tzinfo=ATHENS)


def no_movement_text(days: int, language: str | None) -> str:
    """ "No movement for 3 days", in Greek for a Greek Home Assistant."""
    if (language if isinstance(language, str) else "").lower().startswith("el"):
        return "Καμία κίνηση εδώ και 1 ημέρα" if days == 1 else f"Καμία κίνηση εδώ και {days} ημέρες"
    return "No movement for 1 day" if days == 1 else f"No movement for {days} days"


def status_text(result: TrackingResult, language: str | None, stopped: bool = False) -> str:
    """Return the status in Greek for a Greek Home Assistant, else in English."""
    english = "Delivered - Tracking Stopped" if stopped else result.status
    if not (language if isinstance(language, str) else "").lower().startswith("el"):
        return english
    if stopped:
        return STATUS_TEXT_EL[english]
    if english in ("Not Found", "Error"):
        return STATUS_TEXT_EL[english]
    if result.status_el:
        return result.status_el
    latest = result.latest_event
    if latest and GREEK.search(latest.status or ""):
        return latest.status
    return STATUS_TEXT_EL.get(english, english)


def get_scan_interval(entry: ConfigEntry) -> int:
    """Return the scan interval of an entry in minutes (options first, then data).

    Older versions stored whole hours. One hour was their default and their
    shortest choice, so it becomes the new default; longer ones are kept.
    """
    sources = (entry.options or {}, entry.data)
    for source in sources:
        if CONF_SCAN_INTERVAL in source:
            return _limit_scan_interval(int(source[CONF_SCAN_INTERVAL]))
    for source in sources:
        if CONF_LEGACY_SCAN_INTERVAL_HOURS in source:
            hours = int(source[CONF_LEGACY_SCAN_INTERVAL_HOURS])
            return _limit_scan_interval(hours * 60) if hours > 1 else DEFAULT_SCAN_INTERVAL
    return DEFAULT_SCAN_INTERVAL


def _limit_scan_interval(minutes: int) -> int:
    """Keep a stored scan interval within the allowed range."""
    return min(max(minutes, MIN_SCAN_INTERVAL), MAX_SCAN_INTERVAL)


def build_options(entry: ConfigEntry, tracking_data: list[dict[str, Any]]) -> dict[str, Any]:
    """Build the entry options for a new list of tracking items (other settings are kept)."""
    options = {
        **(entry.options or {}),
        CONF_TRACKING_NUMBERS: tracking_data,
        CONF_SCAN_INTERVAL: get_scan_interval(entry),
    }
    options.pop(CONF_LEGACY_SCAN_INTERVAL_HOURS, None)
    return options


def add_tracking_item(
    tracking_data: list[dict[str, Any]],
    tracking_number: str,
    name: str | None = None,
    courier: str = CourierType.AUTO,
    stop_tracking_delivered: bool = False,
    owner: str | None = None,
) -> list[dict[str, Any]]:
    """Return a new list with the tracking number added (owner is a user ID)."""
    tracking_number = normalize_tracking_number(tracking_number)
    if not tracking_number:
        raise ValueError("Tracking number is required")
    if any(item["tracking_number"] == tracking_number for item in tracking_data):
        raise TrackingNumberExistsError(tracking_number)

    return [
        *tracking_data,
        {
            "tracking_number": tracking_number,
            "name": (name or "").strip() or tracking_number,
            "stop_tracking_delivered": stop_tracking_delivered,
            "courier": courier or CourierType.AUTO,
            "owner": owner or None,
        },
    ]


def remove_tracking_items(
    tracking_data: list[dict[str, Any]], tracking_numbers: list[str]
) -> list[dict[str, Any]]:
    """Return a new list without the given tracking numbers."""
    to_remove = {normalize_tracking_number(number) for number in tracking_numbers}
    missing = to_remove - {item["tracking_number"] for item in tracking_data}
    if missing:
        raise TrackingNumberNotFoundError(", ".join(sorted(missing)))
    return [item for item in tracking_data if item["tracking_number"] not in to_remove]


def rename_tracking_item(
    tracking_data: list[dict[str, Any]], tracking_number: str, name: str
) -> list[dict[str, Any]]:
    """Return a new list with the tracking number renamed."""
    tracking_number = normalize_tracking_number(tracking_number)
    if not any(item["tracking_number"] == tracking_number for item in tracking_data):
        raise TrackingNumberNotFoundError(tracking_number)
    return [
        {**item, "name": name.strip() or tracking_number}
        if item["tracking_number"] == tracking_number
        else item
        for item in tracking_data
    ]


def set_tracking_owner(
    tracking_data: list[dict[str, Any]], tracking_numbers: list[str], owner: str | None
) -> list[dict[str, Any]]:
    """Return a new list with the owner of the given tracking numbers changed."""
    numbers = {normalize_tracking_number(number) for number in tracking_numbers}
    missing = numbers - {item["tracking_number"] for item in tracking_data}
    if missing:
        raise TrackingNumberNotFoundError(", ".join(sorted(missing)))
    return [
        {**item, "owner": owner or None} if item["tracking_number"] in numbers else item
        for item in tracking_data
    ]


def save_tracking_data(
    hass: HomeAssistant, entry: ConfigEntry, tracking_data: list[dict[str, Any]]
) -> None:
    """Store a new list of tracking items (the entry reloads on change)."""
    hass.config_entries.async_update_entry(entry, options=build_options(entry, tracking_data))
