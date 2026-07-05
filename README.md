# PTV Train Departures (Home Assistant / HACS)

A custom HACS integration that follows a person or device_tracker entity and
shows the **nearest train station**, its **next departure**, and any current
**service disruptions**, using the official PTV Timetable API. Works the
same whether the tracked entity is at home or out and about — the nearest
station is re-resolved from wherever it currently is.

## Features
- Config flow: enter your PTV API credentials once, and pick a `person.*` or
  `device_tracker.*` entity to follow (e.g. your phone's device tracker, or
  a `person` entity).
- Every poll — and immediately whenever the tracked entity's state changes
  (e.g. it moves) — the integration calls PTV's Stops Nearby API with that
  entity's current latitude/longitude to find the closest train station,
  then fetches departures + disruptions for it.
- Three sensors:
  - **Nearest Train Station** — name of the closest station right now, with
    `stop_id` and `distance_m` attributes.
  - **Next Departure** — timestamp of the next service, with an
    `upcoming_departures` attribute listing the next few (scheduled/
    estimated time, platform, direction, route, and any disruptions
    attached to that specific service).
  - **Disruptions** — count of currently active disruptions for that
    station, with full titles/descriptions/URLs in attributes.
- Options flow to change the polling interval, number of departures
  fetched, and the search radius (max distance) used to find "nearest".
- Add the integration again to follow a second entity (e.g. a different
  family member, or a work location).

## 1. Get a PTV API developer ID + key (free)
Email **APIKeyRequest@ptv.vic.gov.au** with the subject line:
`PTV Timetable API – request for key`

PTV will reply with a **Developer ID** (a short number) and an **API key**
(a GUID). There's no self-serve signup, so it may take a few days.

## 2. Install via HACS
1. HACS → Integrations → ⋮ → **Custom repositories**.
2. Add this repository URL, category **Integration**.
3. Install "PTV Train Departures", then restart Home Assistant.

## 3. Add the integration
Settings → Devices & Services → **Add Integration** → search "PTV Train
Departures". Enter your Developer ID and API key, then choose the entity
to follow:
- To always use your home location, use your `person.*` entity if it's
  linked to a `device_tracker` reporting GPS, or add a `device_tracker`
  (e.g. via the Home Assistant Companion App on your phone) and pick that.
- Using your phone's companion-app `device_tracker` means "nearest station"
  updates live as you move around — at home it'll show your local station,
  and out and about it'll switch to whatever's actually closest.

## Notes / limitations
- Currently scoped to **metropolitan train** (`route_type=0`). Tram/bus/V-Line
  support would just mean exposing route_type as a config option and reusing
  the same client/coordinator.
- The default search radius is 3 km; stations further than that from the
  tracked entity's location won't be found (adjustable in Options).
- Departures are not filtered by direction/platform — all directions at the
  chosen stop are returned, sorted by time. Use a template sensor or
  automation `choose` on `direction_name`/`platform_number` if you only care
  about one direction.
- Disruptions shown are those PTV attaches to specific departures, plus the
  full "Current" disruption list returned by the API for that stop.
- If the tracked entity temporarily has no GPS fix, the sensors just keep
  showing their last known values until location is available again.
- Respect PTV's API usage guidelines; the default poll interval is 60
  seconds, with an extra immediate refresh whenever the tracked entity's
  state changes.

## Repository layout
```
custom_components/ptv_train/
  __init__.py         # entry setup/unload, live refresh on entity movement
  api.py              # HMAC-SHA1 signed PTV API client (search + nearby + departures)
  config_flow.py       # credentials + entity picker UI
  const.py
  coordinator.py       # resolves nearest stop from tracked entity, polls departures
  sensor.py            # nearest-station + next-departure + disruptions entities
  manifest.json
  strings.json / translations/en.json
hacs.json
```
