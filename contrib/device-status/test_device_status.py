#!/usr/bin/env python3
"""Offscreen self-check: python3 contrib/device-status/test_device_status.py"""
import os
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sandbox = tempfile.TemporaryDirectory()
os.environ["XDG_CONFIG_HOME"] = sandbox.name
sys.dont_write_bytecode = True
loader = SourceFileLoader("device_status", str(Path(__file__).with_name("wivrn-device-status")))
d = module_from_spec(spec_from_loader(loader.name, loader))
loader.exec_module(d)
d.LIGHTHOUSE_RECORDS = Path(sandbox.name, "lighthouse")
d.server_property = lambda _: None

assert d.icon_args("Headset", "Quest Pro", 0) == ("QPRO", False)
assert d.icon_args("Headset", "Quest 3", 0) == ("HMD", False)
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
window.render("Headset connected", rows, {("LHR-1", "Vive Tracker"): "LHR-00000001"}, "USB")
policies = [window.strip.itemAt(i).widget().contextMenuPolicy() for i in range(window.strip.count())]
assert policies.count(d.Qt.ContextMenuPolicy.CustomContextMenu) == 1, "only the device with a serial"
assert "Connected by USB" in window.strip.itemAt(0).widget().toolTip()
assert d.wayvr_strip_image(rows, "USB").toImage() != d.wayvr_strip_image(rows, "Wi-Fi").toImage()

with tempfile.TemporaryDirectory() as folder:
    def link(*lines):
        table = Path(folder, "tcp")
        table.write_text("header\n" + "".join(f"0: {line}\n" for line in lines))
        return d.headset_link([table, Path(folder, "missing")])

    usb4 = "0100007F:261D 0100007F:BBAF 01"
    usb6 = "0000000000000000FFFF00000100007F:261D 0000000000000000FFFF00000100007F:BBAF 01"
    wifi = "0000000000000000FFFF00006401A8C0:261D 0000000000000000FFFF00002A01A8C0:9C40 01"
    assert link(usb4) == "USB" and link(usb6) == "USB" and link(wifi) == "Wi-Fi"
    # listening sockets, other ports and the client end of the same connection are ignored
    assert link("00000000:261D 00000000:0000 0A", "0100007F:BBAF 0100007F:261D 01") is None
assert d.round_trip_ms("ESTAB 0 0 a b\n\t cubic wscale:7,7 rto:204 rtt:4.25/2.1 mss:1448 minrtt:1.9") == 4.25
assert d.round_trip_ms("") is None
window.frame_times.set_latency(4.6)
window.frame_times.refresh()
window.frame_times.refresh()
assert "Wi-Fi 5 ms" in window.frame_times.label.text()
window.frame_times.set_latency(None)
window.frame_times.label_updated = 0
window.frame_times.refresh()
assert "Wi-Fi" not in window.frame_times.label.text()
with tempfile.TemporaryDirectory() as folder:
    server = d.QLocalServer()
    endpoint = folder + "/socket"
    assert server.listen(endpoint)

    def received():
        assert server.waitForNewConnection(2000)
        return d.wants_quit(server.nextPendingConnection())

    d.ask_to_quit(endpoint)
    assert received()
    plain = d.QLocalSocket()
    plain.connectToServer(endpoint)
    assert plain.waitForConnected(500)
    assert not received()
with tempfile.TemporaryDirectory() as folder:
    os.environ["XDG_RUNTIME_DIR"] = folder
    assert not d.resting("LHR-00000001")
    Path(folder, "wivrn-still-LHR-00000001").touch()
    assert d.resting("LHR-00000001") and not d.resting("LHR-00000002")
window.render("Headset connected", [("LHR-1", "Vive Tracker", "Idle")])
assert len(window.breathing_icons) == 1
window.render("Headset connected", [("LHR-1", "Vive Tracker", "Offline")])
assert not window.breathing_icons
from threading import Barrier

barrier = Barrier(3, timeout=5)
calls = []


def fake_power_off(receiver, targets):
    calls.append(receiver)
    barrier.wait()  # only passes if all three run at the same time
    return {b"A": "LHR-A", b"B": "LHR-B", b"C": "LHR-C"}[receiver]


d.receiver_power_off = fake_power_off
d.subprocess.run = lambda *a, **k: type("Scan", (), {
    "stdout": b"Attached lighthouse receiver devices: 3\n\tA\n\tB\n\tC\n"})
assert d.power_off({"LHR-A", "LHR-B", "LHR-C"}) == set()
assert sorted(calls) == [b"A", b"B", b"C"], "no one-at-a-time retries when all answered"
window = d.DeviceWindow()
assert window.pin_button.isChecked(), "pinned by default"
assert window.windowFlags() & d.Qt.WindowType.WindowStaysOnTopHint
window.pin_button.setChecked(False)
assert not window.windowFlags() & d.Qt.WindowType.WindowStaysOnTopHint
window = d.DeviceWindow()
window.state = "Headset connected"
window.update_now_playing("VRChat")
window.playing_since -= 3725
window.update_now_playing("VRChat")
assert window.now.text() == "Now Playing" and window.session.text() == "VRChat · 1:02:05"
window.state = "Waiting for headset"
window.update_now_playing("")
assert window.now.text() == "WiVRn" and window.session.text() == "Waiting for headset"
with tempfile.TemporaryDirectory() as folder:
    os.environ["XDG_RUNTIME_DIR"] = folder
    marker = Path(folder, "wivrn-still-LHR-00000001")
    assert d.resting_status("LHR-00000001") is None
    marker.touch()
    assert d.resting_status("LHR-00000001") == "Idle"
    os.utime(marker, (0, 0))
    assert d.resting_status("LHR-00000001") == "Not moved"
def drawn_height(icon):
    image = icon.toImage()
    rows = [y for y in range(image.height())
            if any(image.pixelColor(x, y).alpha() > 40 for x in range(image.width()))]
    return rows[-1] - rows[0] + 1


height = {kind: drawn_height(d.device_icon(kind, code, True, index)) for kind, code, index in (
    ("Headset", "QPRO", False), ("Left controller", "L", True), ("Right controller", "R", True),
    ("Base station", "B1", False), ("Tracker", "T", False))}
assert height["Left controller"] == height["Right controller"] > height["Headset"] > height["Base station"], height
assert abs(height["Base station"] - height["Tracker"]) <= 2, height


clients = {7: (b"WayVR", 2 | 16), 8: (b"VRChat", 1 | 2 | 4 | 8)}


class Library:
    def mnd_root_update_client_list(self, root):
        return 0

    def mnd_root_get_number_clients(self, root, out):
        out._obj.value = len(clients)
        return 0

    def mnd_root_get_client_id_at_index(self, root, index, out):
        out._obj.value = list(clients)[index]
        return 0

    def mnd_root_get_client_state(self, root, client, out):
        out._obj.value = clients[client.value][1]
        return 0

    def mnd_root_get_client_name(self, root, client, out):
        out._obj.value = clients[client.value][0]
        return 0


runtime = d.Runtime.__new__(d.Runtime)
runtime.root, runtime.lib = True, Library()
assert runtime.playing() == "VRChat", "the overlay is not the game"
now = [1000.0]
d.monotonic = lambda: now[0]
assert d.remembered("LHR-0000000A", "Offline") == "Offline", "never seen: it is off"
assert d.remembered("LHR-0000000A", "On") == "On"
now[0] += 60
assert d.remembered("LHR-0000000A", "Offline") == "Searching" and "Searching" in d.PULSING
now[0] += d.LOST_SECONDS
assert d.remembered("LHR-0000000A", "Offline") == "Offline"
d.remembered("LHR-0000000B", "On")
d.power_off.__globals__["SWITCHED_OFF"]["LHR-0000000B"] = now[0]
now[0] += 3
d.remembered("LHR-0000000B", "On")  # still reporting while it shuts down
now[0] += 10
assert d.remembered("LHR-0000000B", "Offline") == "Offline", "we switched it off"

with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {"XDG_CONFIG_HOME": folder}):
    steam_tracker = "LHR-0000000A"
    manual_tracker = "LHR-0000000B"
    added_tracker = "LHR-0000000C"
    other_device = "LHR-0000000D"
    records = Path(folder, "lighthouse")
    record = records / steam_tracker.lower() / "config.json"
    record.parent.mkdir(parents=True)
    record.write_text(d.json.dumps({
        "device_serial_number": steam_tracker.lower(), "device_class": "generic_tracker",
        "model_number": "Vive Tracker",
    }))
    config = {"port": 9760, d.HOTPLUG_TRACKERS: [manual_tracker.lower()], d.HOTPLUG_EXCLUDE: [other_device]}
    with patch.object(d, "LIGHTHOUSE_RECORDS", records), patch.object(d, "server_property", return_value=None):
        d.save_tracker_config(config, live=False)
        window = d.DeviceWindow()
        assert {row[0] for row in window.device_rows} == {steam_tracker, manual_tracker}
        assert all(row[2] == "Offline" for row in window.device_rows)
        window.open_tracker_settings()
        dialog = window.findChild(d.TrackerSettings)
        dialog.rows[steam_tracker][0].setChecked(False)
        dialog.rows[steam_tracker][1].setChecked(False)
        dialog.serial_input.setText("wrong")
        dialog.add_serial()
        assert len(dialog.rows) == 2
        dialog.serial_input.setText(manual_tracker)
        dialog.add_serial()
        assert len(dialog.rows) == 2
        dialog.serial_input.setText(f" {added_tracker.lower()} ")
        dialog.add_serial()
        assert dialog.rows[added_tracker][1].isChecked()
        dialog.save()
        saved = d.json.loads(d.config_path().read_text())
        assert saved == {
            "port": 9760, d.HOTPLUG_TRACKERS: [manual_tracker.lower(), added_tracker],
            d.HOTPLUG_EXCLUDE: [other_device, steam_tracker],
        }
        window = d.DeviceWindow()
        target = (steam_tracker, "Vive Tracker")
        window.render("Headset connected", [(*target, "Tracking")], {target: steam_tracker})
        assert {row[0] for row in window.device_rows} == {manual_tracker, added_tracker}
        assert window.power_targets == {target: steam_tracker}, "hide only affects the display"

jobs = []
shutdown_calls = []


class DeferredThread:
    def __init__(self, target, daemon):
        self.target = target

    def start(self):
        jobs.append(self.target)


def capture_device_power(targets):
    shutdown_calls.append(targets)
    return set()


def capture_server_stop():
    shutdown_calls.append("stop server")


with patch.object(d, "Thread", DeferredThread), patch.object(d, "power_off", capture_device_power), \
        patch.object(d, "stop_server", capture_server_stop), patch.object(d, "ask_to_quit") as close_dashboard:
    close_button = window.findChild(d.QToolButton, "closeButton")
    window.show()
    close_button.click()
    assert window.isVisible(), "keep status open while shutdown is running"
    jobs.pop(0)()
    assert shutdown_calls == [{steam_tracker}, "stop server"]
    assert not window.isVisible()
    close_dashboard.assert_called_once()
    window = d.DeviceWindow()
    window.show()
    menu_button = window.findChild(d.QToolButton, "menuButton")
    menu_button.menu().actions()[-1].trigger()
    jobs.pop(0)()
    assert shutdown_calls[-2:] == [set(), "stop server"], "the server stops even without power targets"
    assert not window.isVisible()

with patch.object(d, "Thread", DeferredThread), patch.object(d, "power_off", return_value={steam_tracker}), \
        patch.object(d, "stop_server", return_value="Timed out") as stop_server, \
        patch.object(d, "ask_to_quit") as close_dashboard, patch.object(d.QMessageBox, "warning") as warning:
    window = d.DeviceWindow()
    window.show()
    window.close()
    jobs.pop(0)()
    stop_server.assert_called_once()
    close_dashboard.assert_not_called()
    assert "Timed out" in warning.call_args.args[2]
    assert window.isVisible() and not window.closing, "leave status open to retry"

print("ok")
