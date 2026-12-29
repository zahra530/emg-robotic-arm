"""Servo angles per gesture, and gradual movement between them."""

from __future__ import annotations

from typing import Dict, List, Sequence

from .gestures import Gesture

# Five servos, one per finger: index, middle, ring, little, thumb.
# 0 degrees is open, 170 is closed; the thumb is limited to 160 by its linkage.
GESTURE_ANGLES: Dict[Gesture, Sequence[int]] = {
    Gesture.REST: (20, 20, 20, 20, 20),
    Gesture.OPEN_PALM: (0, 0, 0, 0, 20),
    Gesture.FIST: (170, 170, 170, 170, 160),
    Gesture.PEACE: (0, 0, 170, 170, 120),
}


class DryRunDriver:
    """Records the angles instead of driving hardware."""

    def __init__(self) -> None:
        self.last: List[int] = [0, 0, 0, 0, 0]
        self.history: List[List[int]] = []

    def write(self, angles: Sequence[int]) -> None:
        self.last = list(angles)
        self.history.append(list(angles))


class ServoBank:
    """Holds the current angle of each servo and eases towards a target."""

    def __init__(self, driver=None, max_step: int = 12,
                 angles: Dict[Gesture, Sequence[int]] | None = None):
        self.driver = driver or DryRunDriver()
        self.max_step = max_step
        self.angles = dict(angles or GESTURE_ANGLES)
        self.current: List[int] = [0, 0, 0, 0, 0]

    def target_for(self, gesture: Gesture) -> List[int]:
        return list(self.angles[gesture])

    def step_towards(self, target: Sequence[int]) -> List[int]:
        """Move every servo at most ``max_step`` degrees towards its target."""
        if len(target) != len(self.current):
            raise ValueError("target must have one angle per servo")
        moved = []
        for now, want in zip(self.current, target):
            delta = max(-self.max_step, min(self.max_step, want - now))
            moved.append(int(now + delta))
        self.current = moved
        self.driver.write(self.current)
        return list(self.current)
