"""Turning two threshold decisions into a gesture, with debouncing."""

from __future__ import annotations

from enum import Enum


class Gesture(str, Enum):
    REST = "rest"
    FIST = "fist"
    OPEN_PALM = "open_palm"
    PEACE = "peace"


def classify(flexor_active: bool, extensor_active: bool) -> Gesture:
    """Decision table for the two channels.

    Flexor activity closes the hand, extensor activity opens it, and both
    together give the two-finger pattern. The table is the part to edit if a
    different gesture set is wanted.
    """
    if flexor_active and extensor_active:
        return Gesture.PEACE
    if flexor_active:
        return Gesture.FIST
    if extensor_active:
        return Gesture.OPEN_PALM
    return Gesture.REST


class Debouncer:
    """Ignore a new decision until it has repeated ``frames`` times.

    Without this the arm twitches whenever an envelope flickers across the
    threshold for a few milliseconds.
    """

    def __init__(self, frames: int = 3):
        if frames < 1:
            raise ValueError("frames must be at least 1")
        self.frames = frames
        self._candidate: Gesture | None = None
        self._count = 0
        self.current: Gesture = Gesture.REST

    def update(self, decision: Gesture) -> Gesture:
        if decision == self.current:
            self._candidate = None
            self._count = 0
            return self.current
        if decision == self._candidate:
            self._count += 1
        else:
            self._candidate = decision
            self._count = 1
        if self._count >= self.frames:
            self.current = decision
            self._candidate = None
            self._count = 0
        return self.current
