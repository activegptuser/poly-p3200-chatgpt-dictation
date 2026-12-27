"""Align ChatGPT composer dictation with the Calisto 3200 hook state."""

import ctypes as c
from ctypes import wintypes as w
from datetime import datetime
from pathlib import PureWindowsPath
from queue import Empty, Queue
import subprocess
import sys
from threading import Thread

from probe import find_call_interfaces, kernel, open_hid, read_reports


class CallButton:
    def __init__(self):
        self.active = None
        self.mute_button_down = False

    def accept(self, report):
        if len(report) != 2 or report[0] != 0xF0 or report[1] > 0x07:
            return None, False

        flags = report[1]
        active = bool(flags & 0x01)
        mute_down = bool(flags & 0x02)
        mute_press = mute_down and not self.mute_button_down
        self.mute_button_down = mute_down

        # Phone Mute and Flash are pulses. The following steady report clears them.
        if mute_down or flags & 0x04:
            if self.active is None:
                self.active = active
            return None, mute_press
        if active == self.active:
            return None, mute_press
        self.active = active
        return active, mute_press


class DictationSession:
    def __init__(self):
        self.started_window = None
        self.paused_window = None
        self.muted = False

    def follow_report(self, active, mute_press):
        if mute_press:
            self.toggle_mute()
        if active is not None:
            self.follow_hook(active)

    def follow_hook(self, active):
        if not active:
            self.paused_window = None
        if active and self.muted:
            log("LED on, start skipped: mute is on.")
            return
        if active == (self.started_window is not None):
            return
        target, result = send_dictation_shortcut(self.started_window)
        transition = "LED on, start" if active else "LED off, finish"
        log(f"{transition}: {result}")
        if target is not None:
            self.started_window = target if active else None

    def toggle_mute(self):
        self.muted = not self.muted
        log(f"Mute {'on' if self.muted else 'off'}.")

        if self.muted and self.started_window is not None:
            target, result = send_dictation_shortcut(self.started_window)
            log(f"Mute on, pause: {result}")
            if target is not None:
                self.paused_window = target
                self.started_window = None
        elif not self.muted and self.paused_window is not None:
            target, result = send_dictation_shortcut(self.paused_window)
            log(f"Mute off, resume: {result}")
            if target is not None:
                self.started_window = target
                self.paused_window = None


class KeyboardInput(c.Structure):
    _fields_ = [("virtual_key", w.WORD), ("scan_code", w.WORD), ("flags", w.DWORD),
                ("time", w.DWORD), ("extra_info", c.c_size_t)]


class MouseInput(c.Structure):
    _fields_ = [("x", w.LONG), ("y", w.LONG), ("data", w.DWORD), ("flags", w.DWORD),
                ("time", w.DWORD), ("extra_info", c.c_size_t)]


class InputData(c.Union):
    _fields_ = [("keyboard", KeyboardInput), ("mouse", MouseInput)]


class Input(c.Structure):
    _fields_ = [("type", w.DWORD), ("data", InputData)]


user = c.WinDLL("user32", use_last_error=True)
user.GetForegroundWindow.restype = w.HWND
user.GetWindowThreadProcessId.argtypes = [w.HWND, c.POINTER(w.DWORD)]
user.GetWindowThreadProcessId.restype = w.DWORD
user.GetAsyncKeyState.argtypes = [c.c_int]
user.GetAsyncKeyState.restype = c.c_short
user.SendInput.argtypes = [w.UINT, c.POINTER(Input), c.c_int]
user.SendInput.restype = w.UINT
kernel.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
kernel.OpenProcess.restype = w.HANDLE
kernel.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD)]
kernel.QueryFullProcessImageNameW.restype = w.BOOL
kernel.GetPackageFamilyName.argtypes = [w.HANDLE, c.POINTER(w.UINT), w.LPWSTR]
kernel.GetPackageFamilyName.restype = w.LONG
kernel.CreateMutexW.argtypes = [w.LPVOID, w.BOOL, w.LPCWSTR]
kernel.CreateMutexW.restype = w.HANDLE

CTRL, SHIFT, D = 0x11, 0x10, 0x44
KEY_UP = 0x0002
MODIFIERS = (CTRL, SHIFT, 0x12, 0x5B, 0x5C)
HELPER_MUTEX = r"Local\PolyP3200ChatGPTDictation"


def is_chatgpt_window(window):
    if not window:
        return False
    process_id = w.DWORD()
    user.GetWindowThreadProcessId(window, c.byref(process_id))
    process = kernel.OpenProcess(0x1000, False, process_id.value)
    if not process:
        return False
    try:
        image_name = c.create_unicode_buffer(32768)
        length = w.DWORD(len(image_name))
        if not kernel.QueryFullProcessImageNameW(process, 0, image_name, c.byref(length)):
            return False
        if PureWindowsPath(image_name.value).name.casefold() != "chatgpt.exe":
            return False
        family = c.create_unicode_buffer(64)
        capacity = w.UINT(len(family))
        return (kernel.GetPackageFamilyName(process, c.byref(capacity), family) == 0
                and family.value.casefold() == "openai.codex_2p2nqsd0c76g0")
    finally:
        kernel.CloseHandle(process)


def keyboard_event(key, flags):
    return Input(1, InputData(keyboard=KeyboardInput(key, 0, flags, 0, 0)))


def send_dictation_shortcut(expected_window=None):
    window = user.GetForegroundWindow()
    if not is_chatgpt_window(window):
        return None, "ChatGPT is not the active window."
    if expected_window is not None and window != expected_window:
        return None, "Focus the ChatGPT window that started dictation."
    if any(user.GetAsyncKeyState(key) & 0x8000 for key in (*MODIFIERS, D)):
        return None, "A shortcut key or modifier is already held."
    if user.GetForegroundWindow() != window:
        return None, "Focus changed."

    keys = (CTRL, SHIFT, D)
    events = (Input * 6)(*(keyboard_event(key, 0) for key in keys),
                         *(keyboard_event(key, KEY_UP) for key in reversed(keys)))
    sent = user.SendInput(len(events), events, c.sizeof(Input))
    if sent != len(events):
        error = c.get_last_error()
        if sent:
            releases = (Input * 3)(*(keyboard_event(key, KEY_UP) for key in reversed(keys)))
            released = user.SendInput(len(releases), releases, c.sizeof(Input))
            if released != len(releases):
                return None, f"Shortcut incomplete ({sent}/6); cleanup incomplete ({released}/3)."
        return None, f"Shortcut incomplete ({sent}/6 events, Windows error {error})."
    return window, "Sent Ctrl+Shift+D to ChatGPT."


def listen(path, events):
    try:
        with open_hid(path) as handle:
            events.put("Ready. Initial mute is off. Call LED starts/finishes dictation; Mute pauses/resumes it.")
            for report in read_reports(handle):
                events.put(report)
    except OSError as error:
        events.put(error)


def log(message):
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {message}", flush=True)


def run():
    paths = find_call_interfaces()
    if len(paths) != 1:
        log(f"Expected one connected Calisto 3200 Call interface; found {len(paths)}.")
        return 1

    events = Queue()
    Thread(target=listen, args=(paths[0], events), daemon=True).start()
    button = CallButton()
    session = DictationSession()
    while True:
        try:
            event = events.get(timeout=0.25)
        except Empty:
            continue
        if isinstance(event, OSError):
            log(f"P3200 input stopped: {event}")
            return 1
        if isinstance(event, str):
            log(event)
            continue
        session.follow_report(*button.accept(event))


def main():
    mutex = kernel.CreateMutexW(None, False, HELPER_MUTEX)
    status = c.get_last_error()
    if not mutex:
        log(f"Cannot create instance lock (Windows error {status}).")
        return 1
    try:
        if status == 183:
            log("The P3200 helper is already running.")
            return 1
        return run()
    except KeyboardInterrupt:
        log("Stopped.")
        return 0
    except (OSError, subprocess.SubprocessError) as error:
        log(error)
        return 1
    finally:
        kernel.CloseHandle(mutex)


if __name__ == "__main__":
    sys.exit(main())
