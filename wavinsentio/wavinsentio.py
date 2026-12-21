
from typing import List
import json
import struct
import requests
from requests.auth import AuthBase
import time
from datetime import datetime, timedelta, timezone

__title__ = "wavinsentio"
__version__ = "0.5.6"
__author__ = "Tobias Laursen"
__license__ = "MIT"

from enum import Enum

# Seconds to wait for the cloud before giving up on a call
REQUEST_TIMEOUT = 30

# The login service answers wrong credentials with HTTP 400 and one of these messages
INVALID_LOGIN_REASONS = (
    "INVALID_LOGIN_CREDENTIALS",
    "INVALID_PASSWORD",
    "INVALID_EMAIL",
    "EMAIL_NOT_FOUND",
    "USER_DISABLED",
)

class VacationMode(Enum):
    VACATION_MODE_UNSPECIFIED = "VACATION_MODE_UNSPECIFIED"
    VACATION_MODE_ON = "VACATION_MODE_ON"
    VACATION_MODE_OFF = "VACATION_MODE_OFF"

class LockMode(Enum):
    LOCK_MODE_UNSPECIFIED = "LOCK_MODE_UNSPECIFIED"
    LOCK_MODE_LOCKED = "LOCK_MODE_LOCKED"
    LOCK_MODE_UNLOCKED = "LOCK_MODE_UNLOCKED"
    LOCK_MODE_HOTEL = "LOCK_MODE_HOTEL"

class HCMode(Enum):
    HC_MODE_UNSPECIFIED = "HC_MODE_UNSPECIFIED"
    HC_MODE_HEATING = "HC_MODE_HEATING"
    HC_MODE_COOLING  = "HC_MODE_COOLING"

class StandbyMode(Enum):
    STANDBY_MODE_UNSPECIFIED = "STANDBY_MODE_UNSPECIFIED"
    STANDBY_MODE_ON = "STANDBY_MODE_ON"
    STANDBY_MODE_OFF = "STANDBY_MODE_OFF"

def _to_enum(enum_cls, value):
    """Convert an API value to an enum member.

    Devices that have never reported a full configuration leave fields out,
    so missing or unknown values map to the *_UNSPECIFIED member.
    """
    try:
        return enum_cls(value)
    except ValueError:
        return next(m for m in enum_cls if m.name.endswith("_UNSPECIFIED"))

class OutdoorTemperatureSensor:
    def __init__(self, data):
        self.id = data.get("id")
        self.outdoorTemperature = data.get("outdoorTemperature")

class Device:
    def __init__(self, data):
        self.name = data.get("name")
        self.createTime = data.get("createTime")
        self.updateTime = data.get("updateTime")
        self.serialNumber = data.get("serialNumber")
        self.registrationKey = data.get("registrationKey")
        self.firmwareAvailable = data.get("firmwareAvailable")
        self.firmwareInstalled = data.get("firmwareInstalled")
        self.type = data.get("type")
        self.lastHeartbeat = data.get("lastHeartbeat")
        self.lastConfig = LastConfig(data.get("lastConfig") or {})

class WavinSentio():

    """
    Object containing Wavin Sentio's API-methods.
    """

    AUTHOURIZE_URL = "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key=AIzaSyBlAtNI7-2jitPul9I-O4EZcT-n0sIay-g"
    DEVICESERVICE = "https://blaze.wavinsentio.com/wavin.blaze.v1.BlazeDeviceService"


    def __init__(self, email, password):
        self.email = email
        self.password = password
        self.__login()

    def set_temperature(self, device_name, room_id, temperature):
        body = {
                "device_name": device_name,
                "config": {
                    "timestamp": get_utc_timestamp(),
                    "sentio": {
                        "rooms": [
                            {
                                "id": room_id,
                                "setpointTemperature": temperature
                            }
                        ]
                    }
                }
            }
        self.__request("SendDeviceConfig", "", body)

    def set_lock_mode(self, device_name, room_id, lock_mode):
        body = {
                "device_name": device_name,
                "config": {
                    "timestamp": get_utc_timestamp(),
                    "sentio": {
                        "rooms": [
                            {
                                "id": room_id,
                                "lockMode": lock_mode.value
                            }
                        ]
                    }
                }
            }
        self.__request("SendDeviceConfig", "", body)

    def set_HC_mode(self, device_name, hc_mode):
        body = {
                "device_name": device_name,
                "config": {
                    "timestamp": get_utc_timestamp(),
                    "sentio": {
                        "hcMode": hc_mode
                    }
                }
            }
        self.__request("SendDeviceConfig", "", body)

    def set_vacation_mode(self, device_name, vacation_mode : VacationMode):
        body = {
                "device_name": device_name,
                "config": {
                    "timestamp": get_utc_timestamp(),
                    "sentio": {
                        "vacationSettings": {
                            "vacationMode": vacation_mode.value
                        },
                    }
                }
            }
        self.__request("SendDeviceConfig", "", body)

    def set_vacation_mode_until(self, device_name, vacation_mode_until : datetime):
        body = {
                "device_name": device_name,
                "config": {
                    "timestamp": get_utc_timestamp(),
                    "sentio": {
                        "vacationSettings": {
                            "vacationModeUntil": vacation_mode_until.isoformat().replace('+00:00', 'Z')
                        },
                    }
                }
            }
        self.__request("SendDeviceConfig", "", body)

    def set_vacation_mode_room(self, device_name, room_id, vacation_mode : VacationMode):
        body = {
                "device_name": device_name,
                "config": {
                    "timestamp": get_utc_timestamp(),
                    "sentio": {
                        "rooms": [
                            {
                                "id": room_id,
                                "vacationMode": vacation_mode.value
                            }
                        ]
                    }
                }
            }
        self.__request("SendDeviceConfig", "", body)

    def set_standby_mode(self, device_name, standby_mode : StandbyMode ):
        body = {
                "device_name": device_name,
                "config": {
                    "timestamp": get_utc_timestamp(),
                    "sentio": {
                        "standbyMode": standby_mode.value
                    }
                }
            }
        self.__request("SendDeviceConfig", "", body)

    def set_profile(self,code,profile):
        raise Exception("Not implemented yet")
        #endpoint = urljoin("rooms",code)
        #payload = {"returnField": ["code"], "room": {"profile": profile}}
        #return self.__patch(endpoint, payload)

    # private method for handling login
    def __login(self):
        post_data = {"returnSecureToken":True,"email":self.email,"password":self.password,"clientType":"CLIENT_TYPE_WEB"}
        try:
            response = requests.post(self.AUTHOURIZE_URL, data=post_data, timeout=REQUEST_TIMEOUT)
        except requests.exceptions.RequestException as e:
            raise WavinSentioException('Error during login: {}'.format(e)) from e
        if response.status_code == 401 or (
            response.status_code == 400 and any(reason in response.text for reason in INVALID_LOGIN_REASONS)
        ):
            raise UnauthorizedException( 'Wrong login' )
        if response.status_code != 200:
            # This means something else went wrong.
            raise WavinSentioException('Error during login {}'.format(response.text))

        data = response.json()

        self.idToken = data["idToken"]
        self.refreshToken = data["refreshToken"]
        self.access_token_expiration = time.time() + 3500

    def get_devices(self) -> List[Device]:
        devices_data = self.__request("ListDevices", "").json()["devices"]
        devices = list()
        for device_data in devices_data:
            # Not migrated devices are not suppported
            if("platform" not in device_data):
                devices.append( Device(device_data))
        return devices

    def get_device(self,device_name) -> Device:
        device_data = self.__request("GetDevice", "", {"name":device_name}).json()
        return Device(device_data)

    def get_rooms(self, device_name):
        device = self.get_device(device_name)
        return device.lastConfig.sentio.rooms

    def get_room_history(self, device_name, room_id, start, end, interval_minutes=15):
        """Return timestamped room readings as dictionaries. Times must be aware."""
        if start.utcoffset() is None or end.utcoffset() is None:
            raise ValueError("Use timezone-aware datetimes")
        start, end = start.astimezone(timezone.utc), end.astimezone(timezone.utc)
        if start >= end:
            raise ValueError("start must precede end")
        if type(interval_minutes) is not int or interval_minutes not in (5, 10, 15, 30, 60):
            raise ValueError("Expected 5, 10, 15, 30 or 60 minutes")
        body = {
            "deviceName": device_name,
            "roomId": str(room_id),
            "startTime": start.isoformat().replace("+00:00", "Z"),
            "endTime": end.isoformat().replace("+00:00", "Z"),
            "bucketIntervalMinutes": str(interval_minutes),
        }
        response = self.__request("GetSentioRoomTimeSeries", "", body, framed=True)
        return _decode_history(response.content)

    # private method for requesting data from api
    def __request(self, endpoint, params, body=None, framed=False):
        if time.time() > self.access_token_expiration:
            self.__login()
        try:
            url = urljoin(self.DEVICESERVICE, endpoint )
            options = {"json": body if body is not None else {}}
            if framed:
                payload = json.dumps(body).encode("utf-8")
                options = {
                    "data": struct.pack(">BI", 0, len(payload)) + payload,
                    "headers": {"Content-Type": "application/connect+json",
                                "Connect-Protocol-Version": "1"},
                }
            Response = requests.post(url, params=params, auth=BearerAuth(self.idToken),
                                     timeout=REQUEST_TIMEOUT, **options)
        except requests.exceptions.RequestException as e:
            raise WavinSentioException('Error calling {}: {}'.format(endpoint, e)) from e

        if Response.status_code in (401, 403):
            raise UnauthorizedException('Not authorized to call {}'.format(endpoint))
        if not Response.ok:
            raise WavinSentioException('Error calling {}: HTTP {} {}'.format(endpoint, Response.status_code, Response.text[:500]))

        return Response

def urljoin(*parts):
    """
    Join terms together with forward slashes
    Parameters
    ----------
    parts
    Returns
    -------
    str
    """
    # first strip extra forward slashes (except http:// and the likes) and
    # create list
    part_list = []
    for part in parts:
        p = str(part)
        if p.endswith('//'):
            p = p[0:-1]
        else:
            p = p.strip('/')
        part_list.append(p)
    # join everything together
    url = '/'.join(part_list)
    return url

class WavinSentioException(Exception):
    """Raised when a call to the Wavin Sentio cloud fails."""

class UnauthorizedException(WavinSentioException):
    """Raised when the login is wrong or no longer accepted."""

class BearerAuth(AuthBase):
    def __init__(self, token):
        self.token = token

    def __call__(self, r):
        r.headers["Authorization"] = f"Bearer {self.token}"
        return r

class LastConfig:
    def __init__(self, data):
        self.name = data.get("name", "")
        self.timestamp = data.get("timestamp")
        self.sentio = Sentio(data.get("sentio") or {})

class Sentio:
    def __init__(self, data):
        self.title = data.get("title", "")
        self.titlePersonalized = data.get("titlePersonalized", "")
        self.standbyMode = _to_enum(StandbyMode, data.get("standbyMode"))
        self.vacationSettings = VacationSettings(data.get("vacationSettings") or {})
        self.hcMode = _to_enum(HCMode, data.get("hcMode"))
        self.availableHcModes = data.get("availableHcModes") or []
        self.rooms = [Room(r) for r in data.get("rooms") or []]
        if data.get("outdoorTemperatureSensors"):
            self.outdoorTemperatureSensors = [OutdoorTemperatureSensor(o) for o in data.get("outdoorTemperatureSensors")]
        else:
            self.outdoorTemperatureSensors = []

class VacationSettings:
    def __init__(self, data):
        self.vacationMode = _to_enum(VacationMode, data.get("vacationMode"))
        # Workaround for empty value if vacation settings have never been used
        # Sentio App adds one month to current time as default
        if data.get("vacationModeUntil", "") == "":
            self.vacationModeUntil = datetime.now(timezone.utc) + timedelta(days=30)
        else:
            self.vacationModeUntil = datetime.fromisoformat(data.get("vacationModeUntil", ""))

class Room:
    def __init__(self, data):
        self.id = data.get("id", 0)
        self.title = data.get("title", "")
        self.titlePersonalized = data.get("titlePersonalized", "")
        self.airTemperature = data.get("airTemperature", 0)
        self.floorTemperature = data.get("floorTemperature", 0)
        self.humidity = data.get("humidity", 0)
        self.setpointTemperature = data.get("setpointTemperature", 0)
        self.minSetpointTemperature = data.get("minSetpointTemperature", 0)
        self.maxSetpointTemperature = data.get("maxSetpointTemperature", 0)
        self.vacationMode = _to_enum(VacationMode, data.get("vacationMode"))
        self.lockMode = _to_enum(LockMode, data.get("lockMode"))
        self.temperatureState = data.get("temperatureState")
        self.dehumidifierState = data.get("dehumidifierState")
        self.notifications = [Notification(n) for n in data.get("notifications") or []]
        self.temperaturePresets = [TemperaturePreset(p) for p in data.get("temperaturePresets", [])]

class Notification:
    """A notification the controller currently reports, e.g. KEY_ROOM_PERIPHERAL_LOW_BATTERY."""
    def __init__(self, data):
        self.id = data.get("id", "")
        self.timestamp = data.get("timestamp")
        self.severity = data.get("severity", "")
        self.key = data.get("key", "")

class TemperaturePreset:
    def __init__(self, data):
        self.type = (str)(data.get("type", ""))
        self.hcMode = (str)(data.get("hcMode", ""))
        self.setpointTemperature = (int)(data.get("setpointTemperature", 0))
        self.minSetpointTemperature = (int)(data.get("minSetpointTemperature", 0))
        self.maxSetpointTemperature = (int)(data.get("maxSetpointTemperature", 0))

def get_utc_timestamp():
    now = datetime.now(timezone.utc)
    return now.strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _decode_history(data):
    """Decode Connect JSON envelopes, requiring a successful end-of-stream."""
    rows = []
    offset = 0
    while offset + 5 <= len(data):
        flags, size = struct.unpack_from(">BI", data, offset)
        offset += 5
        if flags not in (0, 2) or offset + size > len(data):
            raise WavinSentioException("Invalid or unsupported history frame")
        try:
            item = json.loads(data[offset:offset + size])
        except ValueError as exc:
            raise WavinSentioException("Invalid history JSON") from exc
        offset += size
        if not isinstance(item, dict):
            raise WavinSentioException("Invalid history message")
        if flags == 2:
            if "error" in item:
                raise WavinSentioException("History error: {}".format(item["error"]))
            if offset != len(data):
                raise WavinSentioException("Unexpected data after history trailer")
            return rows
        rows.append(item)
    raise WavinSentioException("Incomplete history stream")
