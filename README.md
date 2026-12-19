# Greek Courier Tracker for Home Assistant

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)
[![GitHub Release](https://img.shields.io/github/release/thanasis00/greek-courier-tracker-hacs.svg)](https://github.com/thanasis00/greek-courier-tracker-hacs/releases)
[![License](https://img.shields.io/github/license/thanasis00/greek-courier-tracker-hacs.svg)](LICENSE)

Track shipments from all major Greek courier services in Home Assistant.

**Supported Couriers:** ELTA, ACS, SpeedEx, Box Now, Courier Center, Geniki Taxydromiki, Skroutz Last Mile, Svuum

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/card-dark.png">
    <img alt="The Greek Courier Tracker dashboard card with four sample shipments" src="docs/card-light.png" width="600">
  </picture>
</p>

## Installation

### Via HACS

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=thanasis00&repository=greek-courier-tracker-hacs&category=integration)

1. HACS → Integrations → ⋮ → Custom repositories
2. Add: `https://github.com/thanasis00/greek-courier-tracker-hacs`
3. Category: Integration
4. Search "Greek Courier Tracker" and install
5. Restart Home Assistant

### Manual

```bash
cd /config/custom_components/
git clone https://github.com/thanasis00/greek-courier-tracker-hacs.git greek_courier_tracker
```

Restart Home Assistant.

## Configuration

1. Settings → Devices & Services → Add Integration
2. Search "Greek Courier Tracker"
3. Optionally enter your first tracking number (you can add more any time)
4. Set the minutes between checks per shipment (default and minimum: 15, see [How often couriers are checked](#how-often-couriers-are-checked))

Later, Configure → Settings lets you change the scan interval, remove delivered shipments automatically a number of days after delivery (off by default), keep removed shipments in a history (see [History of removed shipments](#history-of-removed-shipments)), get a notice when a shipment has had no new update for a number of days (**No movement notice**, off by default; see [Shipments that don't move](#shipments-that-dont-move)), and show the shipments as a to-do list (**Shipments to-do list**, off by default; see [Adding Tracking Numbers](#adding-tracking-numbers)).

### History of removed shipments

By default, removing a shipment deletes it: its sensor and its details are gone. Turn on **Keep removed shipments in the history** in Configure → Settings to keep them instead. A shipment removed in any way (the card, the to-do list, `remove_tracking`, Configure, or the automatic removal after delivery) then stays in the card's **History** section exactly as it was: status, events, courier and owner, frozen. Its courier is never asked again and it has no sensor.

- **Delete from the history after (days)**: kept shipments are deleted this many days after they were removed; `0` (the default) keeps them until you delete them.
- Delete one from the card (the bin icon, click twice) or with the `greek_courier_tracker.delete_history` action.
- Adding a kept number again takes it out of the history and tracks it again.
- Numbers that no courier ever found have nothing worth keeping and are deleted as before.

The history is stored in `.storage/greek_courier_tracker.<entry id>.history` (in Home Assistant backups) and is deleted with the integration.

## How often couriers are checked

The couriers publish no rate limits and the integration uses their public tracking pages, so it asks as little as it can:

| Shipments at one courier | Checked every (at 15 minutes) |
| --- | --- |
| 1 | 15 minutes |
| 2 | 30 minutes |
| 3 | 45 minutes |
| 4 or more | 1 hour (the longest wait) |

- **ACS and Geniki** answer for up to 10 numbers in one request, so all their shipments are checked together every 15 minutes (each further 10 numbers add one interval).
- **Each courier has its own schedule**, so many shipments at one courier don't slow down the others. Requests to a courier go out one at a time, a second apart.
- **Numbers whose courier isn't known yet** are checked at most once an hour, because they may have to ask every courier.
- **Delivered shipments** are no longer checked (only once after a restart, to show their result).
- **A courier that refuses a request** (HTTP 403, 429 or 503) is left alone for 30 minutes, doubling up to 6 hours, or longer if it asks for that. Its shipments keep their last status meanwhile.

A shipment is still checked as soon as you add it. `homeassistant.update_entity` follows this schedule too, so it can't check a courier sooner.

No interval guarantees that a courier won't block you. Home Assistant on a VPS or other data center address is more likely to be blocked than on a home connection.

## Adding Tracking Numbers

The courier is detected automatically unless you pick one: couriers whose number format matches are tried first, and once found, only that courier is asked on later updates. Use whichever is handiest:

- **Dashboard card**: type the tracking number, an optional name and an optional courier, then press Add (see below).
- **Shipments to-do list**: add an item such as `SE123456789GR New shoes` to the *Shipments* list (To-do lists in the sidebar, the mobile app or Assist). The number may have spaces (`SE 123 456 789 GR New shoes`); if the name starts with digits, put a colon before it. Delivered shipments are checked off automatically and deleting an item stops tracking it. The list is optional: turn it on or off with **Shipments to-do list** in Configure → Settings. It is off in new installations and stays on in those set up with version 1.7.1 or earlier. Nothing else needs it; turning it off removes only the list. If no other integration has lists, the *To-do lists* page leaves the sidebar after a restart.
- **Actions**: call `greek_courier_tracker.add_tracking` / `greek_courier_tracker.remove_tracking` from scripts and automations:

  ```yaml
  action: greek_courier_tracker.add_tracking
  data:
    tracking_number: SE123456789GR
    name: New shoes          # optional
    courier: elta            # optional, default: auto
    owner: person.maria      # optional, default: whoever runs the action
  ```

- **Configure**: Settings → Devices & Services → Greek Courier Tracker → ⚙️ Configure, then add, edit or remove tracking numbers or change the scan interval.

### Owners

Every shipment belongs to the person who added it, so the [notification blueprint](#ready-made-blueprint) can notify only their phones. If you add a package for someone else, pick them as the owner:

- **Dashboard card**: the owner dropdown next to Add (shown when more than one person uses Home Assistant). Click the owner of a shipment to change it later.
- **Configure**: the Owner field when adding or editing a tracking number.
- **Actions**: `owner` in `greek_courier_tracker.add_tracking`, or `greek_courier_tracker.set_owner` later:

  ```yaml
  action: greek_courier_tracker.set_owner
  data:
    tracking_number: SE123456789GR
    owner: person.maria      # leave out for a shared shipment
  ```

Shipments without an owner are shared: every phone gets their notifications. Shipments added before owners existed, and those added by automations, are shared until you pick an owner.

## Dashboard Card

The integration ships its own card; there's nothing else to install. Edit a dashboard → Add card → search "Greek Courier Tracker", or add it in YAML:

```yaml
type: custom:greek-courier-tracker-card
```

Each shipment shows its progress in four steps (created → in transit → out for delivery, or ready for pickup at a locker or store → delivered), latest location and time, the expected delivery when the courier gives one (Skroutz Last Mile), and its full history on click. The card follows your Home Assistant language (Greek or English).

When the latest update is a day or more old, the card says how long ago it was ("3 days ago"), and **Checked 10:42** shows when the integration last asked the courier, so you can tell a parcel that waits at a depot from a check that stopped.

When something goes wrong, the step the shipment is at turns orange (a failed delivery attempt, a changed delivery, a shipment on hold) or red (returning or returned to the sender, cancelled, not collected from the locker in time), a note says what happened, and the shipment moves to the top of the list. The progress never goes back: a courier answering with fewer events doesn't undo a step.

| Stage (`stage`) | Meaning |
|-----------------|---------|
| `created` | The sender created the voucher; the courier doesn't have the parcel yet |
| `in_transit` | Picked up, at a hub or between depots |
| `out_for_delivery` | With the courier on the way to you |
| `ready_for_pickup` | Waiting for you at a locker or a store |
| `delivered` | Delivered |

| Problem (`problem`) | Meaning |
|---------------------|---------|
| `attempt_failed` | A delivery attempt failed (nobody home, closed, refused) |
| `rerouted` | The delivery date or address changed |
| `held` | Held: address issue, customs, kept at the depot |
| `returning` | On its way back to the sender |
| `returned` | Back at the sender |
| `cancelled` | Cancelled |
| `expired` | Not collected from the locker in time |

Couriers word their updates differently, and not every courier reports every stage (Box Now has no door delivery, for example). A status the integration doesn't recognise yet is logged once at info level (`custom_components.greek_courier_tracker.couriers.base`); please open an issue with it.

| Option | Default | Description |
|--------|---------|-------------|
| `title` | Shipments | Card title |
| `show_add_form` | `true` | Show the form for adding tracking numbers |
| `show_delivered` | `true` | Show delivered shipments |
| `show_history` | `true` | Show the [history of removed shipments](#history-of-removed-shipments) (when there is one) |
| `show_settings` | `true` | Show the cog that opens the integration's page, where Configure → Settings is (administrators only) |
| `entities` | all | Only show these tracking sensors |
| `entry_id` | first entry | Config entry that new numbers are added to |

If the card doesn't show up right after an update, refresh the browser page.

<details>
<summary>Markdown card alternative</summary>

```yaml
type: markdown
title: "📦 Active Shipments"
content: >
    {% set trackers = states.sensor | selectattr('entity_id', 'search', 'greek_courier_tracker_') | list %}
    {% if trackers | length == 0 %}
    *No shipments are currently being tracked.*
    {% else %}
    {% for tracker in trackers %}
    {%- set t_num = tracker.attributes.tracking_number | default('N/A') -%}
    {%- set c_name = tracker.attributes.courier_name | default('Unknown Courier') -%}
    {%- set display_name = tracker.attributes.tracking_name | default(t_num) %}
    <div style="border: 1px solid var(--divider-color, #444); padding: 16px; border-radius: 10px; margin-bottom: 16px; background-color: var(--secondary-background-color, rgba(0,0,0,0.1));">
    <h3 style="margin-top: 0px; margin-bottom: 12px;">📦 {{ display_name }}</h3>
    <b>Courier:</b> {{ c_name }}<br>
    <b>Tracking:</b> {{ t_num }}<br>
    <b>Status:</b> {{ tracker.state }}
    {%- if tracker.attributes.latest_place %}<br>
    <b>Location:</b> {{ tracker.attributes.latest_place }}
    {%- endif %}
    {%- if tracker.attributes.latest_date %}<br>
    <b>Updated:</b> {{ tracker.attributes.latest_date }} @ {{ tracker.attributes.latest_time }}
    {%- endif %}
    </div>
    {% endfor %}
    {% endif %}
```

</details>

## Notifications

### Ready-made blueprint

[![Open your Home Assistant instance and show the blueprint import dialog with a specific blueprint pre-filled.](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fthanasis00%2Fgreek-courier-tracker-hacs%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Fgreek_courier_tracker%2Fshipment_status_notification.yaml)

Import the blueprint, pick your phones, and you get a notification whenever a shipment changes status (or only when it's delivered; problems such as a failed delivery attempt still come through unless you turn off **Also when something goes wrong**).

When a new version of the integration brings a newer blueprint, **Settings → Repairs** shows what changed, and **Submit** updates the blueprint you imported and reloads the automations that use it (their settings are kept; edits to the blueprint file itself are replaced).

Turn on **Only their own shipments** and each phone only gets the shipments of its owner, the person signed in to the Companion app on it (see [Owners](#owners)). Shared shipments still go to every phone. To mix both, for example only your own shipments on your phone but everything on another, create two automations from the blueprint.

The blueprint's **Which updates** picks how much you hear: **Status changes** (the default, as in earlier versions), **Every update** (also a scan that only changes the place, for example when the parcel moves from one depot to the next), or **New stage only** (created, in transit, out for delivery or ready for pickup, delivered, and problems). **When a shipment doesn't move** forwards the [no movement notice](#shipments-that-dont-move), once you set its days.

### Shipments that don't move

Couriers sometimes don't scan a parcel for days. Set **Configure → Settings → No movement notice after (days)** (0, the default, turns it off) and a shipment with no new update for that many days gets a "No movement for N days" note in the card, and the integration fires `greek_courier_tracker_no_movement` once (again only after a new update and another quiet spell). Delivered, returned and cancelled shipments are left out. The event has the same data as the events below, plus `days`, `last_movement` (ISO time of the latest update) and `text` ("No movement for 3 days", in your Home Assistant language).

### `greek_courier_tracker_status_changed` and `greek_courier_tracker_shipment_updated` events

`greek_courier_tracker_status_changed` fires whenever a tracked shipment changes status. `greek_courier_tracker_shipment_updated` fires for every new update, also when only the place changes (the same "Arrived at" in another depot), and adds `status_changed`, `stage_changed` and `old_stage` to the data below. Your own automations don't need templates:

```yaml
alias: Package delivered
trigger:
  - platform: event
    event_type: greek_courier_tracker_status_changed
    event_data:
      delivered: true
action:
  - service: notify.mobile_app_CHANGEME
    data:
      title: ✅ Package delivered
      message: "{{ trigger.event.data.name }} ({{ trigger.event.data.courier_name }})"
```

| Event data | Description |
|------------|-------------|
| `name`, `tracking_number`, `entity_id` | Which shipment |
| `courier`, `courier_name` | Courier code and name |
| `status`, `old_status` | New and previous status, in your Home Assistant language |
| `status_en` | New status in English |
| `status_category` | delivered, in_transit, created, unknown |
| `delivered` | True when delivered |
| `stage` | created, in_transit, out_for_delivery, ready_for_pickup, delivered |
| `problem`, `old_problem` | New and previous problem (attempt_failed, rerouted, held, returning, returned, cancelled, expired), or empty |
| `problem_text` | The problem in your Home Assistant language |
| `location` | Location of the latest event |
| `estimated_delivery` | Expected delivery, when the courier gives one |
| `owner`, `owner_user_id` | Name and user ID of the owner (empty for shared shipments) |
| `owner_device_ids` | Companion app devices of the owner (empty for shared shipments) |

## Sensor Attributes

| Attribute | Description |
|-----------|-------------|
| `tracking_number` | The tracking number |
| `tracking_name` | The name you gave the shipment |
| `owner`, `owner_user_id` | Name and user ID of the owner (empty for shared shipments) |
| `courier_name` | Full courier name |
| `tracking_url` | The shipment on the courier's own website |
| `status` | Current status in English |
| `status_el` | Current status in Greek |
| `status_category` | delivered, in_transit, created, unknown |
| `stage` | created, in_transit, out_for_delivery, ready_for_pickup, delivered |
| `problem` | attempt_failed, rerouted, held, returning, returned, cancelled, expired, or empty |
| `estimated_delivery` | Expected delivery, when the courier gives one |
| `latest_date` | Date of latest event |
| `latest_time` | Time of latest event |
| `latest_place` | Location of latest event |
| `last_movement` | ISO time of the latest event |
| `stalled` | True when the shipment has had no new update for the days of the no movement notice |
| `events` | All tracking events |
| `delivered` | True if package is delivered |
| `last_updated` | ISO timestamp of last successful API update |

The sensor state is the status in your Home Assistant language (Greek or English).

MIT License
