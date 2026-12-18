"""HD107S buffer and SPI packet output. Requires spidev only on real hardware."""
#!/usr/bin/env python3

import spidev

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
        led_positions=None,
    ):
        if led_count <= 0:
            raise ValueError("led_count must be greater than zero")

        self.led_count = led_count
        self.spi_bus = spi_bus
        self.spi_device = spi_device
        self.spi_speed_hz = spi_speed_hz
        self.secondary_leds = secondary_leds
        self.third_leds = third_leds

        if led_positions is None:
            led_positions = list(range(led_count))
        elif len(led_positions) != led_count:
            raise ValueError("led_positions must contain one position per LED")

        self.led_positions = list(led_positions)

        self.default_brightness = self._clamp(
            default_brightness,
            0,
            31,
        )

        # Buffered state as (red, green, blue, brightness).
        self.leds: list[tuple[int, int, int, int]] = [
            (0, 0, 0, self.default_brightness)
            for _ in range(self.led_count)
        ]

        self.spi = spidev.SpiDev()
        self.spi.open(self.spi_bus, self.spi_device)
        self.spi.max_speed_hz = self.spi_speed_hz
        self.spi.mode = 0

    @staticmethod
    def _clamp(
        value: int | float,
        minimum: int,
        maximum: int,
    ) -> int:
        return max(minimum, min(maximum, round(value)))

    def _validate_index(self, index: int) -> None:
        if not 0 <= index < self.led_count:
            raise IndexError(
                f"LED index {index} is out of range. "
                f"Use 0 to {self.led_count - 1}."
            )

    def _state(
        self,
        red: int,
        green: int,
        blue: int,
        brightness: int,
    ) -> tuple[int, int, int, int]:
        return (
            self._clamp(red, 0, 255),
            self._clamp(green, 0, 255),
            self._clamp(blue, 0, 255),
            self._clamp(brightness, 0, 31),
        )

    def _led_frame(
        self,
        red: int,
        green: int,
        blue: int,
        brightness: int,
    ) -> list[int]:
        return [
            0b11100000 | self._clamp(brightness, 0, 31),
            self._clamp(blue, 0, 255),
            self._clamp(green, 0, 255),
            self._clamp(red, 0, 255),
        ]

    def _make_packet(self) -> list[int]:
        packet: list[int] = []

        # Start frame
        packet.extend([0x00, 0x00, 0x00, 0x00])

        # LED frames
        for red, green, blue, brightness in self.leds:
            packet.extend(
                self._led_frame(
                    red,
                    green,
                    blue,
                    brightness,
                )
            )

        # End frame
        end_bytes = max(4, (self.led_count + 15) // 16)
        packet.extend([0xFF] * end_bytes)

        return packet

    # ------------------------------------------------------------------
    # Exact buffered control
    # ------------------------------------------------------------------

    def set(
        self,
        index: int,
        red: int,
        green: int,
        blue: int,
        brightness: int | None = None,
    ) -> None:
        """
        Set an LED exactly in memory.

        Call apply() when you want to send the buffered state.
        """
        self._validate_index(index)

        if brightness is None:
            brightness = self.default_brightness

        self.leds[index] = self._state(
            red,
            green,
            blue,
            brightness,
        )

    def set_rgb(
        self,
        index: int,
        colour: tuple[int, int, int],
        brightness: int | None = None,
    ) -> None:
        red, green, blue = colour
        self.set(index, red, green, blue, brightness)

    def fill(
        self,
        red: int,
        green: int,
        blue: int,
        brightness: int | None = None,
    ) -> None:
        for index in range(self.led_count):
            self.set(
                index,
                red,
                green,
                blue,
                brightness,
            )

    def clear(self) -> None:
        self.fill(0, 0, 0, brightness=0)

    def apply(self) -> None:
        """
        Send the current state exactly as it is.
        """
        self.spi.xfer2(self._make_packet())

    def clear_and_apply(self) -> None:
        self.clear()
        self.apply()

    def close(self) -> None:
        self.spi.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        try:
            self.clear_and_apply()
        finally:
            self.close()
