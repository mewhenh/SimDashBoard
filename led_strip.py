"""HD107S buffer and SPI packet output. Requires spidev only on real hardware."""

# imported for type checking only
from types import TracebackType

import spidev # pyright: ignore[reportMissingImports]

class HD107SStrip:
    def __init__(
        self,
        led_count: int,
        spi_bus: int = 0,
        spi_device: int = 0,
        spi_speed_hz: int = 8_000_000,
        default_brightness: int = 3,
        secondary_leds: int = 4,
        third_leds: int = 2,
        led_positions: list[int] | None = None
    ) -> None:
        if led_count <= 0:
            raise ValueError("led_count must be greater than zero")
        
        if not 0 <= third_leds <= secondary_leds <= led_count // 2:
            raise ValueError("Invalid LED group sizes")

        self.led_count = led_count
        self.secondary_leds = secondary_leds
        self.third_leds = third_leds

        if led_positions is None:
            led_positions = list(range(led_count))
        elif len(led_positions) != led_count:
            raise ValueError("led_positions must contain one position per LED")

        self.led_positions = list(led_positions)

        self.default_brightness = self._clamp(default_brightness, 0, 31)

        # Each LED stores (red, green, blue, brightness)
        self.leds: list[tuple[int, int, int, int]] = [
            (0, 0, 0, self.default_brightness)
            for _ in range(self.led_count)
        ]

        # SPI Object
        self.spi = spidev.SpiDev()
        # open /dev/spidev0.0
        self.spi.open(spi_bus, spi_device)
        self.spi.max_speed_hz = spi_speed_hz
        # clock rests on 0, data is sampled on the rising edge of the clock
        self.spi.mode = 0

    @staticmethod
    def _clamp(
        value: int | float,
        minimum: int,
        maximum: int,
    ) -> int:
        """Clamp a value to the given range and round to an integer."""
        return max(minimum, min(maximum, round(value)))

    def _validate_index(self, index: int) -> None:
        """Validate that the given LED index is within the valid range for this strip."""
        if not 0 <= index < self.led_count:
            raise IndexError(
                f"LED index {index} is out of range. "
                f"Use 0 to {self.led_count - 1}."
            )

    def _build_led_frame(
        self,
        red: int,
        green: int,
        blue: int,
        brightness: int,
    ) -> list[int]:
        """convert rgb and brightness to spi packet format with led start bits"""
        return [
            # fixed 111 start bits + 5 bits of brightness
            0b11100000 | brightness,
            blue,
            green,
            red,
        ]

    def _build_spi_packet(self) -> list[int]:
        """build the SPI packet to send to the LED strip, including start and end frames"""
        packet: list[int] = []

        # Start frame: 4 bytes of 0
        packet.extend([0x00, 0x00, 0x00, 0x00])

        # LED frames
        for red, green, blue, brightness in self.leds:
            packet.extend(
                self._build_led_frame(
                    red,
                    green,
                    blue,
                    brightness,
                )
            )

        # End frame, 1 byte per 16 LEDs, minimum of 4 bytes
        end_bytes = max(4, (self.led_count + 15) // 16)
        packet.extend([0xFF] * end_bytes)

        return packet

    def set_rgb(
        self,
        index: int,
        colour: tuple[int, int, int],
        brightness: int | None = None,
    ) -> None:
        """Update an LED in the buffer."""

        self._validate_index(index)

        if brightness is None:
            brightness = self.default_brightness

        red, green, blue = colour

        self.leds[index] = (
            self._clamp(red, 0, 255),
            self._clamp(green, 0, 255),
            self._clamp(blue, 0, 255),
            self._clamp(brightness, 0, 31),
        )

    def clear(self) -> None:
        """Turn off all LEDs in the buffer."""
        self.leds[:] = [(0, 0, 0, 0)] * self.led_count

    def apply(self) -> None:
        """Send the current buffer to the LED strip"""
        self.spi.xfer2(self._build_spi_packet())

    def close(self) -> None:
        """Close the SPI connection."""
        self.spi.close()

    def __enter__(self) -> "HD107SStrip":
        """return the strip object"""
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the SPI connection and clear the strip on exit"""
        try:
            self.clear()
            self.apply()
        finally:
            self.close()
