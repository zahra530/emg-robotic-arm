"""Signal conditioning: remove the DC offset, take an envelope, threshold it.

An EMG channel sits on top of a fixed offset (about half the ADC range), so the
raw samples are not centred on zero. The offset has to go before the envelope
means anything: otherwise the RMS is dominated by the offset and a contraction
barely moves it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import numpy as np


@dataclass(frozen=True)
class ChannelCalibration:
    """Baseline offset, rest and maximum levels, and the two switching points.

    ``threshold`` switches the channel on; ``release`` switches it off again,
    set lower so a signal hovering on the boundary does not chatter.
    """

    baseline: float
    rest: float
    maximum: float
    threshold: float
    release: float

    @property
    def span(self) -> float:
        return self.maximum - self.rest


def rectify(samples: Sequence[float]) -> np.ndarray:
    """EMG swings both ways; the magnitude carries the activity."""
    return np.abs(np.asarray(samples, dtype=float))


def moving_rms(samples: Sequence[float], window: int, baseline: float = 0.0) -> np.ndarray:
    """Sliding RMS of the offset-corrected signal."""
    if window < 1:
        raise ValueError("window must be at least 1 sample")
    x = rectify(np.asarray(samples, dtype=float) - baseline)
    if x.size == 0:
        return x
    squared = np.concatenate(([0.0], np.cumsum(x * x)))
    out = np.empty(x.size, dtype=float)
    for i in range(x.size):
        start = max(0, i - window + 1)
        count = i - start + 1
        out[i] = np.sqrt((squared[i + 1] - squared[start]) / count)
    return out


def window_for_rate(sample_rate_hz: float, seconds: float = 0.15) -> int:
    """Window length in samples for a given rate (about 150 ms by default)."""
    if sample_rate_hz <= 0:
        raise ValueError("sample_rate_hz must be positive")
    return max(1, int(round(sample_rate_hz * seconds)))


def calibrate(rest_samples: Sequence[float], max_samples: Sequence[float],
              window: int, fraction: float = 0.35) -> ChannelCalibration:
    """Learn one channel's switching points from two short recordings.

    ``rest_samples`` is a relaxed hold; ``max_samples`` is a hard contraction.
    ``fraction`` places the switch a set part of the way up from rest to
    maximum, which is the number worth tuning per person and per electrode
    placement: too low and the arm reacts to noise, too high and a light
    contraction is missed.
    """
    rest = np.asarray(rest_samples, dtype=float)
    peak_samples = np.asarray(max_samples, dtype=float)
    if rest.size == 0 or peak_samples.size == 0:
        raise ValueError("both recordings need samples")
    if not 0.0 < fraction < 1.0:
        raise ValueError("fraction must be between 0 and 1")

    baseline = float(np.median(rest))
    rest_level = float(np.median(moving_rms(rest, window, baseline)))
    peak = float(np.percentile(moving_rms(peak_samples, window, baseline), 95))
    if peak <= rest_level:
        raise ValueError("maximum contraction must be larger than rest")

    threshold = rest_level + fraction * (peak - rest_level)
    release = rest_level + 0.5 * (threshold - rest_level)
    return ChannelCalibration(baseline=baseline, rest=rest_level, maximum=peak,
                              threshold=threshold, release=release)


def is_active(envelope: float, calibration: ChannelCalibration,
              currently_active: bool = False) -> bool:
    """Whether this channel counts as active, with hysteresis."""
    limit = calibration.release if currently_active else calibration.threshold
    return envelope >= limit
