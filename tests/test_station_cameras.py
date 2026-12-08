"""Drive discovery, frame freshness and hot-plug selection with synthetic devices."""
import json
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from vision.opencv.camera import Frame
from vision.opencv.config import ROOT, Config
from vision.opencv.station_cameras import StationCameras, station_devices
from vision.yolo.station import StationVision


def device(name, index, path, vid=None):
    return SimpleNamespace(name=name, index=index, path=path, vid=vid)


class CameraSelectionTests(unittest.TestCase):
    def setUp(self):
        self.cfg = json.loads((ROOT / "configs/station.json").read_text(encoding="utf8"))
        self.usb = device(self.cfg["camera_name"], 0, "usb#external", 1)
        self.phone = device("DroidCam Video", 1, "root#media")
        self.cameras = StationCameras(self.cfg, Config())
        self.now = 100.0
        self.sequence = 0
        self.pixels = {}
        self.enterContext(patch("vision.opencv.station_cameras.time.monotonic", side_effect=lambda: self.now))
        self.enterContext(patch("vision.opencv.station_cameras.CameraAdapter", side_effect=self.open_reader))

    def open_reader(self, config, *, attempts):
        self.assertEqual(attempts, 1)
        reader = Mock(config=config, stop=threading.Event())
        reader.start.return_value = reader
        reader.thread.is_alive.side_effect = lambda: not reader.stop.is_set()
        identity = next(d.path for d in self.cameras.devices if d.index == config.camera_index)
        def capture():
            pixel = self.pixels.get(identity)
            frame = None if pixel is None else Frame(np.full((3, 4, 3), pixel, np.uint8),
                                                     "", self.now, self.sequence, identity)
            return frame, "", {}
        reader.capture.side_effect = capture
        return reader

    def step(self, usb=None, phone=None, busy=False):
        self.now += 0.5
        self.sequence += 1
        self.pixels = {self.usb.path: usb, self.phone.path: phone}
        selected = self.cameras.poll(busy)
        return selected[0].name if selected else None

    def test_external_usb_then_phone_excludes_laptop_and_other_virtual_devices(self):
        extra = device("USB2.0 HD UVC WebCam", 3, "usb#vid_0001", 1)
        laptop = device("USB2.0 HD UVC WebCam", 4, "usb#vid_13d3&pid_5463&mi_00#xyz", 5075)
        virtual = device("OBS Virtual Camera", 5, "root#obs")
        devices = [self.phone, virtual, extra, laptop, self.usb]
        self.assertEqual(station_devices(devices, self.cfg), [self.usb, extra, self.phone])
        self.assertEqual(station_devices(devices, {"camera_name": self.phone.name}), [self.phone])

    def test_phone_stays_live_until_hotplug_usb_changes_then_returns_after_unplug(self):
        self.cameras.devices = (self.phone,)
        for value in range(4):
            source = self.step(phone=value)
        self.assertEqual(source, self.phone.name)
        self.cameras.devices = (self.usb, self.phone)
        for value in range(5, 10):
            self.assertEqual(self.step(usb=0, phone=value), self.phone.name)
        for value in range(10, 13):
            self.assertEqual(self.step(usb=value, phone=value, busy=True), self.phone.name)
        self.assertEqual(self.step(usb=13, phone=13), self.usb.name)
        self.cameras.devices = (self.phone,)
        self.assertIsNone(self.step(phone=14))
        for value in range(15, 20):
            source = self.step(phone=value)
        self.assertEqual(source, self.phone.name)

    def test_frozen_usb_and_idle_phone_are_rejected_then_changing_phone_wins(self):
        self.cameras.devices = (self.usb, self.phone)
        for value in range(5):
            source = self.step(usb=value, phone=0)
        self.assertEqual(source, self.usb.name)
        for _ in range(10):
            source = self.step(usb=4, phone=0)
        self.assertIsNone(source)
        self.assertIn("frozen", self.cameras.issue)
        for value in range(1, 6):
            source = self.step(usb=4, phone=value)
        self.assertEqual(source, self.phone.name)

    def test_calibration_storage_follows_actual_source(self):
        vision = StationVision(self.cfg)
        usb_paths = (vision.background_path, vision.thresholds_path)
        self.assertEqual(usb_paths[1].name, "thresholds.json")
        vision.profile_camera = self.phone.name
        self.assertEqual(vision.background_path.name, "empty.png")
        self.assertNotEqual(vision.background_path, usb_paths[0])
        self.assertNotEqual(vision.thresholds_path, usb_paths[1])
