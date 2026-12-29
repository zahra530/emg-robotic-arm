"""Unit tests for the signal, gesture and servo logic. Run: python3 -m unittest"""

from __future__ import annotations

import unittest

import numpy as np

from emg_arm.controller import ArmController
from emg_arm.gestures import Debouncer, Gesture, classify
from emg_arm.servo import DryRunDriver, ServoBank
from emg_arm.signal import (calibrate, is_active, moving_rms, rectify,
                            window_for_rate)


class SignalTests(unittest.TestCase):
    def test_rectify_makes_everything_positive(self):
        self.assertEqual(list(rectify([-2, 1, -0.5])), [2.0, 1.0, 0.5])

    def test_moving_rms_of_zero_is_zero(self):
        self.assertEqual(list(moving_rms([0, 0, 0], 2)), [0.0, 0.0, 0.0])

    def test_moving_rms_of_constant_is_that_constant(self):
        values = moving_rms([3, -3, 3, -3], 4)
        self.assertAlmostEqual(values[-1], 3.0, places=6)

    def test_moving_rms_ignores_the_dc_offset(self):
        offset_signal = [512 + value for value in (1, -1, 1, -1)]
        self.assertAlmostEqual(moving_rms(offset_signal, 4, baseline=512)[-1], 1.0, places=6)

    def test_window_for_rate_scales_with_rate(self):
        self.assertEqual(window_for_rate(200, 0.15), 30)
        self.assertEqual(window_for_rate(1000, 0.15), 150)
        with self.assertRaises(ValueError):
            window_for_rate(0)

    def test_calibrate_places_threshold_between_rest_and_maximum(self):
        rng = np.random.default_rng(1)
        rest = 512 + rng.normal(0, 5, 400)
        hard = 512 + rng.normal(0, 120, 400)
        calibration = calibrate(rest, hard, window=30, fraction=0.35)
        self.assertLess(calibration.rest, calibration.threshold)
        self.assertLess(calibration.threshold, calibration.maximum)
        self.assertLess(calibration.release, calibration.threshold)
        self.assertAlmostEqual(calibration.baseline, 512, delta=5)

    def test_calibrate_rejects_a_flat_maximum(self):
        with self.assertRaises(ValueError):
            calibrate([512] * 100, [512] * 100, window=10)

    def test_hysteresis_keeps_a_channel_on_below_the_threshold(self):
        calibration = calibrate(512 + np.random.default_rng(2).normal(0, 5, 300),
                                512 + np.random.default_rng(3).normal(0, 120, 300),
                                window=30)
        between = (calibration.threshold + calibration.release) / 2
        self.assertFalse(is_active(between, calibration, currently_active=False))
        self.assertTrue(is_active(between, calibration, currently_active=True))


class GestureTests(unittest.TestCase):
    def test_decision_table(self):
        self.assertEqual(classify(False, False), Gesture.REST)
        self.assertEqual(classify(True, False), Gesture.FIST)
        self.assertEqual(classify(False, True), Gesture.OPEN_PALM)
        self.assertEqual(classify(True, True), Gesture.PEACE)

    def test_debouncer_needs_repeated_frames(self):
        debouncer = Debouncer(frames=3)
        self.assertEqual(debouncer.update(Gesture.FIST), Gesture.REST)
        self.assertEqual(debouncer.update(Gesture.FIST), Gesture.REST)
        self.assertEqual(debouncer.update(Gesture.FIST), Gesture.FIST)

    def test_debouncer_ignores_a_single_glitch(self):
        debouncer = Debouncer(frames=3)
        debouncer.update(Gesture.FIST)
        debouncer.update(Gesture.FIST)
        debouncer.update(Gesture.FIST)
        self.assertEqual(debouncer.current, Gesture.FIST)
        self.assertEqual(debouncer.update(Gesture.REST), Gesture.FIST)
        self.assertEqual(debouncer.update(Gesture.FIST), Gesture.FIST)


class ServoTests(unittest.TestCase):
    def test_servo_moves_towards_target_without_jumping(self):
        driver = DryRunDriver()
        bank = ServoBank(driver=driver, max_step=10)
        moved = bank.step_towards([170, 170, 170, 170, 160])
        self.assertEqual(moved, [10, 10, 10, 10, 10])
        for _ in range(40):
            bank.step_towards([170, 170, 170, 170, 160])
        self.assertEqual(driver.last, [170, 170, 170, 170, 160])

    def test_target_for_each_gesture_has_five_angles(self):
        bank = ServoBank()
        for gesture in Gesture:
            self.assertEqual(len(bank.target_for(gesture)), 5)


class ControllerTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(11)
        self.controller = ArmController(
            calibrate(512 + rng.normal(0, 5, 400), 512 + rng.normal(0, 120, 400), 30),
            calibrate(512 + rng.normal(0, 5, 400), 512 + rng.normal(0, 120, 400), 30),
            sample_rate_hz=200,
        )

    def test_rest_stays_at_rest(self):
        rng = np.random.default_rng(12)
        gesture = Gesture.REST
        for sample in 512 + rng.normal(0, 5, 400):
            gesture = self.controller.process(int(sample), int(sample))
        self.assertEqual(gesture, Gesture.REST)

    def test_flexor_contraction_gives_a_fist(self):
        rng = np.random.default_rng(13)
        gesture = Gesture.REST
        for _ in range(400):
            gesture = self.controller.process(int(512 + rng.normal(0, 120)),
                                              int(512 + rng.normal(0, 5)))
        self.assertEqual(gesture, Gesture.FIST)

    def test_both_channels_give_peace(self):
        rng = np.random.default_rng(14)
        gesture = Gesture.REST
        for _ in range(400):
            gesture = self.controller.process(int(512 + rng.normal(0, 120)),
                                              int(512 + rng.normal(0, 120)))
        self.assertEqual(gesture, Gesture.PEACE)


if __name__ == "__main__":
    unittest.main()
