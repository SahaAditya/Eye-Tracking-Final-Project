"""
Gaze input for record_session.py.

TobiiGaze reads the gaze point of a Tobii Eye Tracker 5 directly from the Tobii
Stream Engine library that Tobii Experience installs (no extra download). It runs
in a background thread at the tracker's rate (~33 Hz).

MouseGaze uses the mouse position instead, and SimGaze makes random gaze, so the
recorder can be tested without the tracker.

All sources give samples as (t_ms, x_norm, y_norm, valid), where t_ms is on the
clock of now_ms() and x/y are 0..1 of the screen (top left = 0, 0).
"""
import ctypes as ct
import math
import random
import threading
import time

import config as C

_PERF0 = time.perf_counter()
_UNIX0_MS = time.time() * 1000.0


def now_ms():
    """Unix time in ms, from the high-resolution performance counter."""
    return _UNIX0_MS + (time.perf_counter() - _PERF0) * 1000.0


class _GazePoint(ct.Structure):
    _fields_ = [("timestamp_us", ct.c_int64), ("validity", ct.c_int), ("position_xy", ct.c_float * 2)]


_GAZE_CB = ct.CFUNCTYPE(None, ct.POINTER(_GazePoint), ct.c_void_p)
_URL_CB = ct.CFUNCTYPE(None, ct.c_char_p, ct.c_void_p)

TOBII_VALIDITY_VALID = 1
TOBII_ERROR_CONNECTION_FAILED = 5
TOBII_ERROR_TIMED_OUT = 6
TOBII_FIELD_OF_USE_STORE_OR_TRANSFER_TRUE = 2


class GazeSource:
    """Common interface: start/stop recording and read the latest sample."""
    name = "gaze"

    def __init__(self):
        self._lock = threading.Lock()
        self._recording = False
        self._buffer = []
        self.latest = None            # (t_ms, x_norm, y_norm, valid)

    def _push(self, sample):
        with self._lock:
            self.latest = sample
            if self._recording:
                self._buffer.append(sample)

    def start_recording(self):
        with self._lock:
            self._buffer = []
            self._recording = True

    def stop_recording(self):
        with self._lock:
            self._recording = False
            out, self._buffer = self._buffer, []
        return out

    def poll(self):
        """Called every frame by the main loop (only MouseGaze needs it)."""

    def close(self):
        pass


class TobiiGaze(GazeSource):
    name = "Tobii"

    def __init__(self, dll_path=None):
        super().__init__()
        self.dll = ct.CDLL(dll_path or C.TOBII_STREAM_ENGINE_DLL)
        self.dll.tobii_api_create.argtypes = [ct.POINTER(ct.c_void_p), ct.c_void_p, ct.c_void_p]
        self.dll.tobii_enumerate_local_device_urls.argtypes = [ct.c_void_p, _URL_CB, ct.c_void_p]
        self.dll.tobii_device_create.argtypes = [ct.c_void_p, ct.c_char_p, ct.c_int, ct.POINTER(ct.c_void_p)]
        self.dll.tobii_gaze_point_subscribe.argtypes = [ct.c_void_p, _GAZE_CB, ct.c_void_p]
        self.dll.tobii_wait_for_callbacks.argtypes = [ct.c_int, ct.POINTER(ct.c_void_p)]
        self.dll.tobii_device_process_callbacks.argtypes = [ct.c_void_p]
        self.dll.tobii_device_reconnect.argtypes = [ct.c_void_p]
        self.dll.tobii_system_clock.argtypes = [ct.c_void_p, ct.POINTER(ct.c_int64)]
        self.dll.tobii_gaze_point_unsubscribe.argtypes = [ct.c_void_p]
        self.dll.tobii_device_destroy.argtypes = [ct.c_void_p]
        self.dll.tobii_api_destroy.argtypes = [ct.c_void_p]

        self.api = ct.c_void_p()
        self._check(self.dll.tobii_api_create(ct.byref(self.api), None, None), "tobii_api_create")
        urls = []
        url_cb = _URL_CB(lambda u, _: urls.append(u))
        self._check(self.dll.tobii_enumerate_local_device_urls(self.api, url_cb, None), "enumerate devices")
        if not urls:
            raise RuntimeError("No Tobii eye tracker found. Is it plugged in and is Tobii Experience running?")
        self.url = urls[0].decode()
        self.device = ct.c_void_p()
        self._check(self.dll.tobii_device_create(self.api, urls[0], TOBII_FIELD_OF_USE_STORE_OR_TRANSFER_TRUE,
                                                 ct.byref(self.device)), "tobii_device_create")
        self.offset_ms = 0.0
        self.sync_clock()
        self._cb = _GAZE_CB(self._on_gaze)        # keep a reference so it is not garbage collected
        self._check(self.dll.tobii_gaze_point_subscribe(self.device, self._cb, None), "gaze subscribe")
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    @staticmethod
    def _check(err, what):
        if err != 0:
            raise RuntimeError(f"Tobii Stream Engine: {what} failed (error {err})")

    def sync_clock(self):
        """Find the offset between the tracker clock (us) and now_ms(). Done at the start
        of every recording so the gaze timestamps line up with the screen timing."""
        best = None
        for _ in range(15):
            ts = ct.c_int64()
            a = now_ms()
            self.dll.tobii_system_clock(self.api, ct.byref(ts))
            b = now_ms()
            if best is None or b - a < best[0]:
                best = (b - a, (a + b) / 2 - ts.value / 1000.0)
        self.offset_ms = best[1]

    def _on_gaze(self, gp, _):
        g = gp.contents
        valid = g.validity == TOBII_VALIDITY_VALID
        x, y = (float(g.position_xy[0]), float(g.position_xy[1])) if valid else (math.nan, math.nan)
        self._push((g.timestamp_us / 1000.0 + self.offset_ms, x, y, valid))

    def _loop(self):
        devs = (ct.c_void_p * 1)(self.device)
        while self._running:
            err = self.dll.tobii_wait_for_callbacks(1, devs)
            if err not in (0, TOBII_ERROR_TIMED_OUT):
                time.sleep(0.05)
            err = self.dll.tobii_device_process_callbacks(self.device)
            if err == TOBII_ERROR_CONNECTION_FAILED:
                self.dll.tobii_device_reconnect(self.device)
                time.sleep(0.2)

    def close(self):
        self._running = False
        self._thread.join(timeout=2)
        self.dll.tobii_gaze_point_unsubscribe(self.device)
        self.dll.tobii_device_destroy(self.device)
        self.dll.tobii_api_destroy(self.api)


class MouseGaze(GazeSource):
    """Mouse position as gaze, sampled once per frame. For testing without the tracker."""
    name = "mouse"

    def __init__(self, screen_w, screen_h):
        super().__init__()
        self.w, self.h = screen_w, screen_h

    def poll(self):
        import pygame
        x, y = pygame.mouse.get_pos()
        self._push((now_ms(), x / self.w, y / self.h, True))


class SimGaze(GazeSource):
    """Random fixations at ~33 Hz in a background thread. Used by --selftest."""
    name = "simulated"

    def __init__(self, hz=33.0):
        super().__init__()
        self._running = True
        self.hz = hz
        self.follow = None            # set to (x, y) to look at a validation target
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        cx, cy, left = 0.5, 0.5, 0
        while self._running:
            if self.follow is not None:
                cx, cy, left = self.follow[0] + 0.008, self.follow[1] - 0.006, 0
            elif left <= 0:
                cx, cy = random.uniform(0.15, 0.85), random.uniform(0.1, 0.9)
                left = random.randint(4, 12)
            left -= 1
            valid = random.random() > 0.03
            self._push((now_ms(), cx + random.gauss(0, 0.004), cy + random.gauss(0, 0.004), valid))
            time.sleep(1 / self.hz)

    def close(self):
        self._running = False
