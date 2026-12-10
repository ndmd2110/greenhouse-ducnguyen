"""Phase 12 (optional): MQTT broker bridge.

Started from the app lifespan ONLY when `MQTT_BROKER_URL` is set. With no broker URL the app,
the sampler and the dashboard socket work exactly the same, which is the course demo path.

- Subscribes to `greenhouse/devices/{device_id}/reading` and passes the JSON payload to
  DeviceReadingIngest (Phase 5 translator with source "mqtt" -> ReadingIngest). Unknown
  devices and bad payloads are logged and dropped.
- Publishes the retained sampling config on `greenhouse/devices/{device_id}/config`.

The broker socket lives here in infrastructure; the domain never opens it.
"""
from __future__ import annotations

import json
import logging
from typing import Optional
from urllib.parse import urlparse
from uuid import UUID

from src.application.readings.device_ingest import DeviceReadingIngest
from src.application.readings.service import ReadingIngest
from src.domain.sensors.errors import DeviceNotFoundError, SensorReadError
from src.domain.sensors.reading import SOURCE_MQTT
from src.infrastructure.adapters.sensors.selector import select_sensor_port
from src.infrastructure.event_wiring import build_event_bus
from src.infrastructure.persistence.base import SessionLocal
from src.infrastructure.persistence.device_repository import DeviceRepository
from src.infrastructure.persistence.reading_repository import ReadingRepository

logger = logging.getLogger(__name__)

TOPIC_PREFIX = "greenhouse/devices"
READING_TOPIC = f"{TOPIC_PREFIX}/+/reading"


def reading_topic(device_id: UUID) -> str:
    return f"{TOPIC_PREFIX}/{device_id}/reading"


def config_topic(device_id: UUID) -> str:
    return f"{TOPIC_PREFIX}/{device_id}/config"


def parse_device_id(topic: str) -> Optional[UUID]:
    """`greenhouse/devices/<uuid>/reading` -> UUID, anything else -> None."""
    parts = topic.split("/")
    if len(parts) != 4 or parts[0] != "greenhouse" or parts[1] != "devices" or parts[3] != "reading":
        return None
    try:
        return UUID(parts[2])
    except ValueError:
        return None


def handle_reading_message(topic: str, raw_payload: bytes) -> None:
    """One broker message -> translator -> ingest, in its own DB session and EventBus."""
    device_id = parse_device_id(topic)
    if device_id is None:
        logger.warning("MQTT: ignoring message on unexpected topic %s", topic)
        return
    try:
        payload = json.loads(raw_payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        logger.warning("MQTT: dropping non-JSON payload for device %s", device_id)
        return
    with SessionLocal() as session:
        devices, readings = DeviceRepository(session), ReadingRepository(session)
        ingest = ReadingIngest(devices, readings, select_sensor_port, build_event_bus(session))
        try:
            DeviceReadingIngest(devices, ingest).ingest_payload(device_id, payload, SOURCE_MQTT)
        except DeviceNotFoundError:
            logger.warning("MQTT: unknown device %s, message dropped", device_id)
        except SensorReadError as err:
            logger.warning("MQTT: bad reading for device %s dropped: %s", device_id, err)


class MqttBridge:
    def __init__(self, broker_url: str) -> None:
        parsed = urlparse(broker_url if "://" in broker_url else f"mqtt://{broker_url}")
        self._host = parsed.hostname or "localhost"
        self._port = parsed.port or 1883
        self._client = None

    def start(self) -> None:
        import paho.mqtt.client as mqtt  # imported lazily: not needed without a broker

        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="greenhouse-backend")

        def on_connect(client, _userdata, _flags, reason_code, _properties=None):
            logger.info("MQTT connected to %s:%s (%s)", self._host, self._port, reason_code)
            client.subscribe(READING_TOPIC, qos=1)

        def on_message(_client, _userdata, message):
            try:
                handle_reading_message(message.topic, message.payload)
            except Exception:
                logger.exception("MQTT: failed to handle message on %s", message.topic)

        client.on_connect = on_connect
        client.on_message = on_message
        client.reconnect_delay_set(min_delay=1, max_delay=30)
        client.connect_async(self._host, self._port)
        client.loop_start()  # paho's own network thread
        self._client = client

    def stop(self) -> None:
        if self._client is not None:
            self._client.loop_stop()
            self._client.disconnect()
            self._client = None

    def publish_sampling_config(self, device_id: UUID, interval_seconds: int, tracking_enabled: bool) -> None:
        if self._client is None:
            return
        body = json.dumps({"sampling_interval_seconds": interval_seconds, "tracking_enabled": tracking_enabled})
        self._client.publish(config_topic(device_id), body, qos=1, retain=True)


_bridge: Optional[MqttBridge] = None


def start_bridge(broker_url: str) -> MqttBridge:
    global _bridge
    _bridge = MqttBridge(broker_url)
    _bridge.start()
    return _bridge


def stop_bridge() -> None:
    global _bridge
    if _bridge is not None:
        _bridge.stop()
        _bridge = None


def get_config_publisher():
    """For SamplingService: a publish function when the broker is running, else None."""
    return _bridge.publish_sampling_config if _bridge is not None else None
