"""Receive semicolon-separated SimHub fields on a background thread."""
import time
import threading
import json
from datetime import datetime


LOGGING_ENABLED = False  # telemetry logging


class TelemetryStore:
    def __init__(self, log_file="telemetry.jsonl"):
        self._data = {}
        self._last_update = 0.0
        self._serial_connected = False
        self._lock = threading.Lock()

        # Logging
        self._log_file = log_file
        self._last_log_time = None
        self._rx_fps = 0.0

        # Only open the log file if logging is enabled
        self._log_handle = None
        if LOGGING_ENABLED:
            self._log_handle = open(
                self._log_file,
                "a",
                buffering=1,
                encoding="utf-8"
            )

    def update_from_line(self, line):
        parsed = parse_telemetry_line(line)
        if not parsed:
            return
        now = time.monotonic()

        # Publish values and receive timing together under the same lock.
        with self._lock:
            if self._last_log_time is not None:
                interval = now - self._last_log_time
                if interval > 0:
                    self._rx_fps = 1.0 / interval
            self._last_log_time = now
            # Preserve the existing merge policy until the exact packet schema
            # is recorded. SimHub normally sends every field on each packet.
            self._data.update(parsed)
            self._last_update = now

        # Save this telemetry packet only if logging is enabled
        if LOGGING_ENABLED:
            log_entry = {
                "timestamp": datetime.now().isoformat(timespec="milliseconds"),
                "unix_time": time.time(),
                "rx_fps": round(self._rx_fps, 2),
                "interval_ms": round(
                    (1.0 / self._rx_fps) * 1000
                    if self._rx_fps > 0
                    else 0,
                    2
                ),
                "data": parsed
            }

            self._write_log(log_entry)

    def _write_log(self, entry):
        if not LOGGING_ENABLED or self._log_handle is None:
            return

        try:
            self._log_handle.write(
                json.dumps(entry, separators=(",", ":")) + "\n"
            )
            self._log_handle.flush()
        except Exception as error:
            print("Log error:", error)

    def set_serial_connected(self, connected):
        with self._lock:
            self._serial_connected = connected

    def get(self, key, default=None, value_type=str):
        with self._lock:
            value = self._data.get(key, default)

        if value is None:
            return default

        try:
            return value_type(value)
        except (ValueError, TypeError):
            return default

    def snapshot(self):
        with self._lock:
            return dict(self._data)

    def age(self):
        with self._lock:
            if self._last_update == 0:
                return None
            return time.monotonic() - self._last_update

    def is_data_arriving(self, max_age=2.0):
        """
        Returns True if telemetry data was received within max_age seconds.
        """
        age = self.age()
        return age is not None and age <= max_age

    def is_serial_connected(self):
        """
        Returns True if the serial port is currently connected.
        """
        with self._lock:
            return self._serial_connected

    def get_rx_fps(self):
        """
        Returns the current telemetry receive rate.
        """
        with self._lock:
            return self._rx_fps

    def close(self):
        """
        Close the telemetry log file.
        """
        if self._log_handle is not None:
            try:
                self._log_handle.close()
            except Exception:
                pass


def parse_telemetry_line(line):
    result = {}

    for part in line.strip().split(";"):
        if "=" not in part:
            continue

        key, value = part.split("=", 1)
        if key.strip():
            result[key.strip()] = value.strip()

    return result


def start_serial_reader(
    telemetry,
    serial_port="/dev/ttyGS0",
    baudrate=115200,
    stop_event=None,
):
    if stop_event is None:
        stop_event = threading.Event()
    thread = threading.Thread(
        target=_serial_reader_loop,
        args=(telemetry, serial_port, baudrate, stop_event),
        daemon=True
    )
    thread.start()
    return thread


def _serial_reader_loop(telemetry, serial_port, baudrate, stop_event):
    import serial

    while not stop_event.is_set():
        try:
            with serial.Serial(serial_port, baudrate, timeout=0.2) as connection:
                # This means the local device opened, not that SimHub is sending.
                telemetry.set_serial_connected(True)
                pending = b""
                while not stop_event.is_set():
                    raw = connection.readline()
                    if not raw:
                        continue
                    pending += raw
                    if len(pending) > 65536:
                        pending = b""
                        continue
                    if not pending.endswith(b"\n"):
                        continue
                    line = pending.decode("utf-8", errors="replace").strip()
                    pending = b""
                    if line:
                        telemetry.update_from_line(line)
        except serial.SerialException as error:
            print("Serial error:", error)
            telemetry.set_serial_connected(False)
            stop_event.wait(1.0)
        finally:
            telemetry.set_serial_connected(False)
