"""Run the pipeline end to end on synthetic signals, with no hardware.

    python3 simulate.py

Thresholds are calibrated from a rest recording and two maximum contractions,
then a scripted sequence of gestures is replayed and the debounced output is
compared with the script. The numbers printed come from signals generated in
this file, not from measurements on the physical arm.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Sequence

import numpy as np

from emg_arm.controller import ArmController
from emg_arm.gestures import Gesture
from emg_arm.signal import calibrate, window_for_rate
from emg_arm.servo import DryRunDriver, ServoBank

SAMPLE_RATE = 200.0
BASELINE = 512.0
REST_AMPLITUDE = 6.0
CONTRACTION_AMPLITUDE = 130.0


def raw_channel(active: bool, samples: int, rng: np.random.Generator) -> np.ndarray:
    amplitude = CONTRACTION_AMPLITUDE if active else REST_AMPLITUDE
    signal = rng.normal(0.0, amplitude, samples)
    return np.clip(BASELINE + signal, 0, 1023)


@dataclass
class Segment:
    gesture: Gesture
    seconds: float
    flexor_on: bool
    extensor_on: bool


def script() -> List[Segment]:
    return [
        Segment(Gesture.REST, 1.5, False, False),
        Segment(Gesture.FIST, 2.0, True, False),
        Segment(Gesture.REST, 1.0, False, False),
        Segment(Gesture.OPEN_PALM, 2.0, False, True),
        Segment(Gesture.REST, 1.0, False, False),
        Segment(Gesture.PEACE, 2.0, True, True),
        Segment(Gesture.REST, 1.0, False, False),
    ]


def render(segments: Sequence[Segment], rng: np.random.Generator):
    flexor: List[float] = []
    extensor: List[float] = []
    truth: List[Gesture] = []
    for segment in segments:
        n = int(segment.seconds * SAMPLE_RATE)
        flexor.extend(raw_channel(segment.flexor_on, n, rng))
        extensor.extend(raw_channel(segment.extensor_on, n, rng))
        truth.extend([segment.gesture] * n)
    return np.array(flexor), np.array(extensor), truth


def calibrate_from(flexor: np.ndarray, extensor: np.ndarray):
    """Rest from the first second; maximum from each contraction segment."""
    window = window_for_rate(SAMPLE_RATE)
    rest_end = int(1.0 * SAMPLE_RATE)
    flexor_start, flexor_end = int(1.0 * SAMPLE_RATE), int(2.5 * SAMPLE_RATE)
    extensor_start, extensor_end = int(2.5 * SAMPLE_RATE), int(4.0 * SAMPLE_RATE)

    flexor_cal = calibrate(flexor[:rest_end], flexor[flexor_start:flexor_end], window)
    extensor_cal = calibrate(extensor[:rest_end], extensor[extensor_start:extensor_end], window)
    return flexor_cal, extensor_cal


def main() -> None:
    rng = np.random.default_rng(7)

    cal_f, cal_e, _ = render([
        Segment(Gesture.REST, 1.0, False, False),
        Segment(Gesture.FIST, 1.5, True, False),
        Segment(Gesture.OPEN_PALM, 1.5, False, True),
    ], rng)
    flexor_cal, extensor_cal = calibrate_from(cal_f, cal_e)

    print("Calibration (raw ADC counts, 0-1023)")
    for name, cal in (("flexor", flexor_cal), ("extensor", extensor_cal)):
        print(f"  {name:9s} offset {cal.baseline:6.1f}  rest {cal.rest:5.1f}  max {cal.maximum:5.1f}  "
              f"on at {cal.threshold:5.1f}  off at {cal.release:5.1f}")

    driver = DryRunDriver()
    controller = ArmController(flexor_cal, extensor_cal,
                               sample_rate_hz=SAMPLE_RATE,
                               servos=ServoBank(driver=driver))

    flexor, extensor, truth = render(script(), rng)

    settle = controller.window + 20
    correct = 0
    scored = 0
    transitions: List[str] = []
    previous = controller.debouncer.current
    for i, (f, e) in enumerate(zip(flexor, extensor)):
        gesture = controller.process(int(round(f)), int(round(e)))
        if gesture != previous:
            transitions.append(f"  t={i / SAMPLE_RATE:5.2f}s  {previous.value:9s} -> {gesture.value}")
            previous = gesture
        if i >= settle:
            scored += 1
            correct += int(gesture == truth[i])

    print("\nDetected transitions")
    print("\n".join(transitions) if transitions else "  none")

    accuracy = 100.0 * correct / scored if scored else 0.0
    print(f"\nFrame agreement with the script: {accuracy:.1f}% of {scored} scored samples")
    print(f"Final servo angles: {driver.last}")


if __name__ == "__main__":
    main()
