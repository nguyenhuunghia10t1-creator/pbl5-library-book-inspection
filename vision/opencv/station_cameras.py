"""Select a changing USB or DroidCam feed without interrupting a working preview to probe."""
from dataclasses import replace
import logging
import threading
import time
import zlib

import cv2
from cv2_enumerate_cameras import enumerate_cameras

from .camera import CameraAdapter


def station_devices(devices, cfg):
    preferred = cfg["camera_name"].casefold()
    ignored = {name.casefold() for name in cfg.get("camera_ignore", [])}
    ranked = []
    for device in devices:
        name = device.name.casefold()
        path = (device.path or "").casefold()
        if name == preferred and (not cfg.get("camera_auto") or "droidcam" not in name):
            rank = 0
        elif not cfg.get("camera_auto") or name in ignored or any(tag in path for tag in ignored if tag):
            continue
        elif "droidcam" in name:
            rank = 2
        elif device.vid is not None and "usb#" in path:
            rank = 1
        else:
            continue
        ranked.append((rank, device))
    return [device for _, device in sorted(ranked, key=lambda item: (item[0], item[1].name, item[1].path or ""))]


class Feed:
    def __init__(self, reader, now):
        self.reader = reader
        self.started = now
        self.last_good = now
        self.key = self.fingerprint = None
        self.changed = 0.0
        self.changes = 0
        self.first_change = None
        self.last_packet_at = None

    def sample(self, now, cfg):
        packet, _, _ = self.reader.capture()
        if packet is None or now - packet.monotonic > cfg["frame_age_s"]:
            return None
        self.last_packet_at = packet.monotonic
        key = packet.camera_session_id, packet.sequence
        if self.key != key:
            if self.key is None or self.key[0] != key[0]:
                self.fingerprint, self.changes, self.changed = None, 0, 0.0
                self.first_change = None
            fingerprint = zlib.crc32(memoryview(packet.image))
            if self.fingerprint is not None and fingerprint != self.fingerprint:
                self.changed = packet.monotonic
                if self.first_change is None:
                    self.first_change = packet.monotonic
                self.changes += 1
            self.fingerprint, self.key = fingerprint, key
        if (self.changes >= 2 and self.changed - self.first_change >= 0.4
                and now - self.changed <= cfg["frozen_s"]):
            self.last_good = now
            return packet
        return None


class StationCameras:
    def __init__(self, cfg, geometry):
        self.cfg, self.geometry = cfg, geometry
        self.devices = ()
        self.feeds = {}
        self.retired = {}
        self.retry_at = {}
        self.selected = None
        self.issue = "Đang tìm camera USB hoặc DroidCam"
        self.frozen_since = None
        self.closed = threading.Event()
        self.discovery = threading.Thread(target=self._discover, daemon=True, name="camera-discovery")

    def _discover(self):
        while not self.closed.is_set():
            try:
                self.devices = tuple(station_devices(enumerate_cameras(cv2.CAP_MSMF), self.cfg))
            except Exception:
                logging.getLogger(__name__).exception("Cannot enumerate station cameras")
                self.devices = ()
            self.closed.wait(2)

    def _retire(self, identity, now, delay=0):
        reader = self.feeds.pop(identity).reader
        reader.stop.set()
        self.retired[identity] = reader
        self.retry_at[identity] = now + delay

    def poll(self, busy=False):
        now = time.monotonic()
        devices = self.devices
        ordered = {(d.path or d.name): d for d in devices}
        for identity, reader in list(self.retired.items()):
            if not reader.thread.is_alive():
                del self.retired[identity]
        for identity, feed in list(self.feeds.items()):
            if identity not in ordered or (
                feed.changes < 2 and feed.reader.config.camera_index != ordered[identity].index
            ):
                self._retire(identity, now)

        ready = {}
        warming = False
        for identity, device in ordered.items():
            feed = self.feeds.get(identity)
            if feed is None:
                if ready or warming or identity in self.retired or now < self.retry_at.get(identity, 0):
                    continue
                config = replace(self.geometry, camera_index=device.index, backend="msmf")
                feed = self.feeds[identity] = Feed(CameraAdapter(config, attempts=1).start(), now)
            packet = feed.sample(now, self.cfg)
            if packet is not None:
                ready[identity] = (device, packet, feed.changed)
            elif not feed.reader.thread.is_alive() or now - feed.last_good > 15:
                self._retire(identity, now, delay=5)
            elif now - feed.started < 3:
                warming = True

        if not ready:
            self.selected = None
            self.frozen_since = next((
                feed.changed or feed.started for feed in self.feeds.values()
                if feed.last_packet_at is not None and now - feed.last_packet_at <= self.cfg["frame_age_s"]
                and now - (feed.changed or feed.started) > self.cfg["frozen_s"]
            ), None)
            self.issue = ("Đang chờ hình thay đổi từ camera" if self.feeds
                          else "Đang tìm camera USB hoặc DroidCam")
            if self.frozen_since is not None:
                self.issue = "Camera is repeating a frozen frame"
            return None
        chosen = self.selected if busy and self.selected in ready else next(iter(ready))
        self.selected = chosen
        self.frozen_since = None
        lower = False
        for identity in ordered:
            if lower and identity in self.feeds:
                self._retire(identity, now)
            lower = lower or identity == chosen
        return ready[chosen]

    def close(self):
        self.closed.set()
        for feed in self.feeds.values():
            feed.reader.stop.set()
        self.discovery.join(timeout=2)
        for reader in [*(f.reader for f in self.feeds.values()), *self.retired.values()]:
            reader.release()
