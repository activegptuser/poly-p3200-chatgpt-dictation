"""Read Calisto 3200 USB button reports without accessing the microphone."""

import ctypes as c
from ctypes import wintypes as w
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import re
import subprocess
import sys
import threading
import time


kernel = c.WinDLL("kernel32", use_last_error=True)
kernel.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
kernel.CreateFileW.restype = w.HANDLE
kernel.ReadFile.argtypes = [w.HANDLE, w.LPVOID, w.DWORD, c.POINTER(w.DWORD), w.LPVOID]
kernel.ReadFile.restype = w.BOOL
kernel.CloseHandle.argtypes = [w.HANDLE]
kernel.CloseHandle.restype = w.BOOL
kernel.GetSystemDirectoryW.argtypes = [w.LPWSTR, w.UINT]
kernel.GetSystemDirectoryW.restype = w.UINT
invalid_handle = c.c_void_p(-1).value
hid_guid = "{4d1e55b2-f16f-11cf-88cb-001111000030}"


@contextmanager
def open_hid(path):
    handle = kernel.CreateFileW(path, 0x80000000, 3, None, 3, 0, None)
    if handle == invalid_handle:
        raise c.WinError(c.get_last_error())
    try:
        yield handle
    finally:
        kernel.CloseHandle(handle)


def read_reports(handle):
    report = c.create_string_buffer(4096)
    size = w.DWORD()
    while kernel.ReadFile(handle, report, len(report), c.byref(size), None):
        yield report.raw[:size.value]
    raise c.WinError(c.get_last_error())


def find_interfaces():
    directory = c.create_unicode_buffer(32768)
    length = kernel.GetSystemDirectoryW(directory, len(directory))
    if not length or length >= len(directory):
        raise c.WinError(c.get_last_error())
    pnputil = Path(directory.value) / "pnputil.exe"
    listing = subprocess.check_output(
        [str(pnputil), "/enum-interfaces", "/enabled", "/class", hid_guid],
        creationflags=subprocess.CREATE_NO_WINDOW,
        timeout=5,
    ).decode("oem", errors="replace")
    prefix = r"\\?\HID#VID_047F&PID_014C&MI_00&Col"
    return re.findall(re.escape(prefix) + r"\d+#[^\s]+", listing, re.I)


def find_call_interfaces():
    return [path for path in find_interfaces() if "&col04#" in path.lower()]


def read_buttons(path, ready, opened):
    collection = re.search(r"&col\d+", path, re.I)[0][1:]
    try:
        with open_hid(path) as handle:
            print(f"{collection} ready", flush=True)
            opened.append(collection)
            ready.set()
            for report in read_reports(handle):
                timestamp = datetime.now().isoformat(timespec="milliseconds")
                print(f"{timestamp} {collection} {report.hex(' ')}", flush=True)
    except OSError as error:
        print(f"{collection}: {error}", flush=True)
    finally:
        ready.set()


def main():
    paths = find_interfaces()
    if not paths:
        print("No connected Calisto 3200 HID interfaces.", flush=True)
        return 1

    opened = []
    for path in paths:
        ready = threading.Event()
        threading.Thread(target=read_buttons, args=(path, ready, opened), daemon=True).start()
        ready.wait()
    if not opened:
        return 1

    seconds = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    print(f"Listening for {seconds} seconds. Hold the Call button, then release it.", flush=True)
    time.sleep(seconds)
    print("Capture finished.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
