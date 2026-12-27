"""Start the P3200 listener while a Windows ChatGPT app window is open."""

import ctypes as c
from ctypes import wintypes as w
import logging
import os
from pathlib import Path
import subprocess
import sys
import time

from probe import find_call_interfaces, kernel
from toggle import HELPER_MUTEX, is_chatgpt_window, user


APP_DIR = Path(__file__).resolve().parent
WATCHER_MUTEX = r"Local\PolyP3200Startup"
STOP_EVENT = r"Local\PolyP3200StartupStop"
POLL_MS = 1500
RETRY_SECONDS = 5
WAIT_TIMEOUT = 258
ERROR_FILE_NOT_FOUND = 2
ERROR_ALREADY_EXISTS = 183
SYNCHRONIZE = 0x00100000
EVENT_MODIFY_STATE = 0x0002
GW_OWNER = 4
WINDOW_CALLBACK = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)

user.EnumWindows.argtypes = [WINDOW_CALLBACK, w.LPARAM]
user.EnumWindows.restype = w.BOOL
user.IsWindowVisible.argtypes = [w.HWND]
user.IsWindowVisible.restype = w.BOOL
user.GetWindow.argtypes = [w.HWND, w.UINT]
user.GetWindow.restype = w.HWND
kernel.OpenMutexW.argtypes = [w.DWORD, w.BOOL, w.LPCWSTR]
kernel.OpenMutexW.restype = w.HANDLE
kernel.CreateEventW.argtypes = [w.LPVOID, w.BOOL, w.BOOL, w.LPCWSTR]
kernel.CreateEventW.restype = w.HANDLE
kernel.OpenEventW.argtypes = [w.DWORD, w.BOOL, w.LPCWSTR]
kernel.OpenEventW.restype = w.HANDLE
kernel.SetEvent.argtypes = [w.HANDLE]
kernel.SetEvent.restype = w.BOOL
kernel.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
kernel.WaitForSingleObject.restype = w.DWORD


def chatgpt_open():
    found = False

    @WINDOW_CALLBACK
    def inspect(window, _):
        nonlocal found
        if user.IsWindowVisible(window) and not user.GetWindow(window, GW_OWNER):
            found = is_chatgpt_window(window)
        return not found

    c.set_last_error(0)
    completed = user.EnumWindows(inspect, 0)
    if not found and not completed:
        raise c.WinError(c.get_last_error())
    return found


def mutex_exists(name):
    handle = kernel.OpenMutexW(SYNCHRONIZE, False, name)
    if handle:
        kernel.CloseHandle(handle)
        return True
    error = c.get_last_error()
    if error == ERROR_FILE_NOT_FOUND:
        return False
    raise c.WinError(error)


def manual_worker_running():
    return mutex_exists(HELPER_MUTEX)


def launch_worker():
    interpreter = Path(sys.executable).with_name("python.exe")
    with (APP_DIR / "dictation.log").open("ab") as output:
        return subprocess.Popen(
            [str(interpreter), "-E", "-S", "-B", "-u", str(APP_DIR / "toggle.py")],
            cwd=APP_DIR, stdin=subprocess.DEVNULL, stdout=output,
            stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW,
        )


class Watcher:
    def __init__(self):
        self.worker = None
        self.retry_at = 0

    def stop_worker(self):
        if self.worker is not None:
            if self.worker.poll() is None:
                self.worker.terminate()
                self.worker.wait(timeout=5)
                logging.info("Stopped HID listener (PID %s)", self.worker.pid)
            self.worker = None

    def tick(self, app_open, now):
        if not app_open:
            self.stop_worker()
            self.retry_at = 0
            return
        if self.worker is not None:
            exit_code = self.worker.poll()
            if exit_code is None:
                return
            logging.info("HID listener exited (%s)", exit_code)
            self.worker = None
            self.retry_at = now + RETRY_SECONDS
        if now < self.retry_at:
            return
        self.retry_at = now + RETRY_SECONDS
        if not manual_worker_running() and len(find_call_interfaces()) == 1:
            self.worker = launch_worker()
            logging.info("Started HID listener (PID %s)", self.worker.pid)


def request_stop():
    event = kernel.OpenEventW(EVENT_MODIFY_STATE, False, STOP_EVENT)
    if not event:
        error = c.get_last_error()
        if error == ERROR_FILE_NOT_FOUND and not mutex_exists(WATCHER_MUTEX):
            return
        raise c.WinError(error)
    try:
        if not kernel.SetEvent(event):
            raise c.WinError(c.get_last_error())
    finally:
        kernel.CloseHandle(event)
    deadline = time.monotonic() + 8
    while mutex_exists(WATCHER_MUTEX):
        if time.monotonic() >= deadline:
            raise TimeoutError("The P3200 watcher did not exit in time.")
        time.sleep(0.1)


def watch():
    mutex = kernel.CreateMutexW(None, False, WATCHER_MUTEX)
    error = c.get_last_error()
    if not mutex:
        raise c.WinError(error)
    event = None
    watcher = Watcher()
    try:
        if error == ERROR_ALREADY_EXISTS:
            return
        event = kernel.CreateEventW(None, True, False, STOP_EVENT)
        if not event:
            raise c.WinError(c.get_last_error())
        logging.info("Watching for ChatGPT windows (PID %s)", os.getpid())
        delay = 0
        while (signal := kernel.WaitForSingleObject(event, delay)) == WAIT_TIMEOUT:
            try:
                watcher.tick(chatgpt_open(), time.monotonic())
            except (OSError, subprocess.SubprocessError) as issue:
                logging.warning("Watcher check failed: %s", issue)
            delay = POLL_MS
        if signal != 0:
            raise c.WinError(c.get_last_error())
    finally:
        try:
            watcher.stop_worker()
        finally:
            if event:
                kernel.CloseHandle(event)
            kernel.CloseHandle(mutex)


def main():
    if sys.argv[1:] == ["--stop"]:
        request_stop()
        return
    if sys.argv[1:]:
        raise SystemExit("Usage: startup.py [--stop]")
    logging.basicConfig(filename=APP_DIR / "startup.log", encoding="utf-8",
                        level=logging.INFO, format="%(asctime)s %(message)s")
    try:
        watch()
    except (OSError, subprocess.SubprocessError):
        logging.exception("P3200 startup watcher stopped")
        raise


if __name__ == "__main__":
    main()
