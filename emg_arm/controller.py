"""The loop that ties sampling, thresholds and servos together."""

from __future__ import annotations

from collections import deque
from typing import Deque, Tuple

from .gestures import Debouncer, Gesture, classify
from .servo import ServoBank
from .signal import ChannelCalibration, is_active, moving_rms, window_for_rate


class ArmController:
    """Feed it raw samples; it returns the gesture the arm is holding."""

    def __init__(self, flexor: ChannelCalibration, extensor: ChannelCalibration,
                 sample_rate_hz: float = 200.0, envelope_seconds: float = 0.15,
                 debounce_frames: int = 5, servos: ServoBank | None = None):
        self.flexor = flexor
        self.extensor = extensor
        self.sample_rate_hz = sample_rate_hz
        self.window = window_for_rate(sample_rate_hz, envelope_seconds)
        self._flexor_window: Deque[float] = deque(maxlen=self.window)
        self._extensor_window: Deque[float] = deque(maxlen=self.window)
        self.debouncer = Debouncer(debounce_frames)
        self.servos = servos or ServoBank()
        self._flexor_on = False
        self._extensor_on = False

    def envelope(self, channel: str) -> float:
        if channel == "flexor":
            window, calibration = self._flexor_window, self.flexor
        else:
            window, calibration = self._extensor_window, self.extensor
        if not window:
            return 0.0
        return float(moving_rms(list(window), len(window), calibration.baseline)[-1])

    def process(self, flexor_raw: int, extensor_raw: int) -> Gesture:
        """One sample in, the debounced gesture out."""
        self._flexor_window.append(float(flexor_raw))
        self._extensor_window.append(float(extensor_raw))
        self._flexor_on = is_active(self.envelope("flexor"), self.flexor, self._flexor_on)
        self._extensor_on = is_active(self.envelope("extensor"), self.extensor, self._extensor_on)
        gesture = self.debouncer.update(classify(self._flexor_on, self._extensor_on))
        self.servos.step_towards(self.servos.target_for(gesture))
        return gesture

    def state(self) -> Tuple[float, float]:
        """Current (flexor, extensor) envelope, for logging."""
        return self.envelope("flexor"), self.envelope("extensor")
