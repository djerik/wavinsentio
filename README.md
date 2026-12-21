# Wavin Sentio
> API Wrapper for Wavin Sentio underfloor heating system.

Enables you to query status of thermostats and change target temperature

## Usage example
### Room history (experimental)

Room history uses an unofficial Connect RPC. Use timezone-aware datetimes.
The client accepts intervals of 5, 10, 15, 30 or 60 minutes and defaults to 15.

All five intervals returned complete series for one room on 20 December 2026
(288, 144, 96, 48 and 24 readings respectively). These queries included the
start timestamp and excluded the end timestamp.

An earlier live test on firmware 18.4.0 returned 96 readings in seven rooms
and 95 in two rooms for a 24-hour query at 15-minute intervals. Both shorter
series ended one interval earlier. The oldest sampled UTC day with data was
1 December 2025. Queries for the first UTC day of each month from January
through November 2025 returned no rows. The retention period remains
undetermined.

The result is a list of dictionaries. Sensor fields may be absent.
Store email and password in a private JSON file outside the repository (mode 0600).

```python
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from wavinsentio.wavinsentio import WavinSentio

config = Path.home() / ".config/sentio/credentials.json"
credentials = json.loads(config.read_text(encoding="utf-8"))
ws = WavinSentio(credentials["email"], credentials["password"])
device = ws.get_devices()[0]  # First controller
end = datetime.now(timezone.utc)
for room in ws.get_rooms(device.name):
    rows = ws.get_room_history(device.name, room.id, end - timedelta(days=1), end)
    print(room.titlePersonalized or room.title, len(rows), rows[:1])
```


## Release History

* 0.1.0
    * The first proper release
* 0.2.0
    * Added setTemperature, setProfile and refresh token logic
* 0.2.1
    * PyPi push
* 0.2.2
    * Cleaned folder structure
* 0.2.3
    * Fixed error handling
* 0.3.0
    * Added get_location including outdoor temperature
* 0.4.1
    * Changed base URL for Wavin Sentio service
* 0.5.0
    * Àdded support for new Sentio v18 firmware
* 0.5.1
    * Fix StandbyMode and other small fixes
* 0.5.2
    * Added outdoor temperature and other small fixes
* 0.5.3
    * Fix for empty vacationModeUntil
* 0.5.4
    * Fix typo in 0.5.3
* 0.5.5
    * Fix timezone bug
