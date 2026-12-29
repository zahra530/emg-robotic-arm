"""Reading the two EMG channels from an MCP3008 over SPI, or from a simulator."""

from __future__ import annotations

from typing import List, Protocol, Sequence

import numpy as np


class ChannelSource(Protocol):
    def read(self, channel: int) -> int:
        """Return a raw 10-bit sample (0-1023) for this channel."""


class Mcp3008:
    """Minimal MCP3008 reader.

    The chip is an 8-channel, 10-bit ADC driven over SPI. Two of its channels
    carry the EMG sensors; the rest are unused here.
    """

    def __init__(self, bus: int = 0, device: int = 0, clock_hz: int = 1_350_000):
        import spidev  # imported lazily so the rest of the package runs anywhere

        self._spi = spidev.SpiDev()
        self._spi.open(bus, device)
        self._spi.max_speed_hz = clock_hz

    def read(self, channel: int) -> int:
        if not 0 <= channel <= 7:
            raise ValueError("MCP3008 channels are 0-7")
        # Start bit, single-ended, channel select; then two bytes back.
        request = [1, (8 + channel) << 4, 0]
        reply = self._spi.xfer2(request)
        return ((reply[1] & 0x03) << 8) | reply[2]

    def close(self) -> None:
        self._spi.close()


def to_volts(raw: int, reference: float = 3.3) -> float:
    """Convert a 10-bit reading to volts against the ADC reference."""
    if not 0 <= raw <= 1023:
        raise ValueError("raw sample must be 0-1023")
    return raw * reference / 1023.0


class ScriptedSource:
    """Replays a list of (flexor, extensor) raw samples, for tests and demos."""

    def __init__(self, samples: Sequence[Sequence[int]]):
        self._samples = [tuple(int(v) for v in pair) for pair in samples]
        self._index = 0

    def read(self, channel: int) -> int:
        if channel not in (0, 1):
            raise ValueError("scripted source has two channels")
        if not self._samples:
            return 512
        pair = self._samples[min(self._index, len(self._samples) - 1)]
        if channel == 1:
            self._index += 1
        return pair[channel]

    @property
    def finished(self) -> bool:
        return self._index >= len(self._samples)


def synthetic_emg(active: bool, samples: int, level: float = 0.9,
                  noise: float = 0.04, rng: np.random.Generator | None = None) -> List[float]:
    """Zero-mean noise at rest; a larger amplitude burst when active."""
    rng = rng or np.random.default_rng(0)
    amplitude = level if active else noise
    return list(rng.normal(0.0, amplitude, samples))
