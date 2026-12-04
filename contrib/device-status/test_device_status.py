#!/usr/bin/env python3
"""Offscreen self-check: python3 contrib/device-status/test_device_status.py"""
import os
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
import sys

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.dont_write_bytecode = True
loader = SourceFileLoader("device_status", str(Path(__file__).with_name("wivrn-device-status")))
d = module_from_spec(spec_from_loader(loader.name, loader))
loader.exec_module(d)

assert d.icon_args("Headset", "Quest Pro", 0) == ("HMD", False)
assert d.icon_args("Left controller", "Valve Knuckles Left") == ("L", True)
assert d.icon_args("Base station", "LHB-1", 2) == ("B2", False)
assert d.icon_args("LHR-0", "Vive Tracker", 3) == ("T3", False)
assert d.receiver_list(b"Attached lighthouse receiver devices: 2\n\tAAA\n\tBBB\n") == [b"AAA", b"BBB"]
assert d.selected_device(b"LHR-0123ABCD: Connected to receiver AAA\n", b"AAA") == "LHR-0123ABCD"

runtime = d.Runtime.__new__(d.Runtime)
runtime.root = None


def fake_battery(root, index, present, charging, charge):
    present._obj.value = index == 1
    return 0


runtime.battery = fake_battery
assert runtime.has_battery(1) and not runtime.has_battery(2)
runtime.battery = None
assert not runtime.has_battery(1)

app = d.QApplication([])
rows = [("Headset", "Quest Pro", "Streaming"), ("Left controller", "Knuckles Left", "Connected"),
        ("LHR-1", "Vive Tracker", "Tracking"), ("Base station", "LHB-1", "Lighthouse devices active")]
window = d.DeviceWindow()
window.render("Headset connected", rows)
assert window.strip.count() == len(rows)
assert not d.wayvr_strip_image(rows).isNull()
print("ok")
