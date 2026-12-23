"""Receive semicolon-separated SimHub fields on a background thread."""
import time
import threading
import serial # pyright: ignore[reportMissingModuleSource]

# Max data size for a single telemetry line. If the buffer exceeds this size, it is cleared.
MAX_BUFFER_SIZE: int = 512 # Bytes

# Serial communication
SERIAL_PORT: str = "/dev/ttyGS0"
BAUD_RATE: int = 115_200

# Timeouts in seconds
SERIAL_TIMEOUT: float = 0.2
RECONNECT_DELAY: float = 1.0
DATA_TIMEOUT: float = 2.0

REQUIRED_FIELDS: set[str] = {
    "rpmLINQ",
    "rpmLegacy",
    "optimalRpmLINQ",
    "optimalRpmLegacy",
    "maxRpmLINQ",
    "maxRpmLegacy",
    "speed",
    "pitLimiter",
    "pitLimitSpeed",
    "tcLINQ",
    "absLINQ",
    "greenFlag",
    "yellowFlag",
    "blueFlag",
    "whiteFlag",
}


class TelemetryStore:
    def __init__(self) -> None:
        self._data: dict[str, str] = {}
        self._last_update: float | None = None
        self._last_wrong_data: float | None = None
        self._serial_connected: bool = False
        self._lock = threading.Lock()


    def update_from_line(self, line: str) -> None:
        """Parse a telemetry line and update the store."""
        parsed = parse_telemetry_line(line)
        if not REQUIRED_FIELDS.issubset(parsed):
            self.report_wrong_data()
            return

        # seconds since the pc started, monotonic clock
        now = time.monotonic()

        # Publish values and receive timing together under the same lock.
        with self._lock:
            self._data = parsed
            self._last_update = now

    def report_wrong_data(self) -> None:
        """Remember when a message arrived that could not be used."""
        with self._lock:
            self._last_wrong_data = time.monotonic()

    def set_serial_connected(self, connected: bool) -> None:
        """Set the serial connection status."""
        with self._lock:
            self._serial_connected = connected
            
            if not connected:
                self._data.clear()
                self._last_update = None
                self._last_wrong_data = None

    def snapshot(self) -> dict[str, str]:
        """Return a copy of the current telemetry data."""

        with self._lock:
            return self._data.copy()

    def is_data_arriving(self) -> bool:
        """Check whether usable telemetry arrived recently."""
        with self._lock:
            return is_recent(self._last_update)

    def is_wrong_data_arriving(self) -> bool:
        """Check whether unusable data arrived recently."""
        with self._lock:
            return is_recent(self._last_wrong_data)

    def is_serial_connected(self) -> bool:
        """Returns True if the serial port is currently connected."""
        with self._lock:
            return self._serial_connected


def is_recent(timestamp: float | None) -> bool:
    """Check whether a timestamp is within the data timeout."""
    if timestamp is None:
        return False

    return time.monotonic() - timestamp <= DATA_TIMEOUT


def parse_telemetry_line(line: str) -> dict[str, str]:
    """Turn the Simhub telemetry line into a dictionary of key-value pairs."""
    result = {}

    for part in line.strip().split(";"):
        if "=" not in part:
            continue

        key, value = part.split("=", 1)
        if key.strip():
            result[key.strip()] = value.strip()

    return result


def start_serial_reader(
    telemetry: TelemetryStore,
    stop_event: threading.Event,
    serial_port: str = SERIAL_PORT,
    baudrate: int = BAUD_RATE,
) -> threading.Thread:
    """Start the background telemetry reader."""

    thread = threading.Thread(
        target=_serial_reader_loop,
        args=(telemetry, serial_port, baudrate, stop_event),
        daemon=True,
    )

    thread.start()
    return thread


def _serial_reader_loop(
    telemetry: TelemetryStore,
    serial_port: str,
    baudrate: int,
    stop_event: threading.Event,
) -> None:
    """Open the serial port and reconnect after a serial error."""

    while not stop_event.is_set():
        try:
            with serial.Serial(
                serial_port,
                baudrate,
                timeout=SERIAL_TIMEOUT,
            ) as connection:

                telemetry.set_serial_connected(True)
                _read_telemetry(connection, telemetry, stop_event)

        except serial.SerialException as error:
            print("Serial error:", error)

        finally:
            telemetry.set_serial_connected(False)

        stop_event.wait(RECONNECT_DELAY)


def _read_telemetry(
    connection: serial.Serial,
    telemetry: TelemetryStore,
    stop_event: threading.Event,
) -> None:
    """Collect complete telemetry messages and discard oversized lines."""

    receive_buffer = b""
    discarding_line = False

    while not stop_event.is_set():
        chunk = connection.read_until(size=MAX_BUFFER_SIZE)

        if not chunk:
            continue

        line_complete = chunk.endswith(b"\n")

        # Ignore the remainder of an oversized message
        if discarding_line or len(receive_buffer) + len(chunk) > MAX_BUFFER_SIZE:
            telemetry.report_wrong_data()
            receive_buffer = b""
            discarding_line = not line_complete
            continue

        receive_buffer += chunk

        if line_complete:
            line = receive_buffer.decode("utf-8", errors="replace").strip()
            receive_buffer = b""

            if line:
                telemetry.update_from_line(line)