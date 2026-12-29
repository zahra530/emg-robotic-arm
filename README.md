# EMG-controlled robotic arm: control logic

Python implementation of the control logic for a two-channel EMG-driven robotic hand. Two muscle-signal channels are read through an MCP3008 ADC, smoothed into an envelope, compared against a calibrated threshold, and turned into positions for five servos.

## The physical arm

![The hand copying a peace sign from the wearer's arm](demo.gif)

*Video of the physical arm from the final-year project, not of the code in this repository. Full clip: [youtube.com/shorts/51Cp5qGOYp0](https://youtube.com/shorts/51Cp5qGOYp0)*

The clip shows the build this logic was written for: EMG electrodes on the forearm, the ADC on a breadboard, a Raspberry Pi, and the servo-driven hand. What is in this repository is the control logic on its own, and it runs in simulation here.

## How it works

1. **Sample.** The MCP3008 is a 10-bit ADC read over SPI. Two of its channels carry the EMG sensors on the forearm, one over the flexor muscles and one over the extensor muscles, sampled at 200 Hz.
2. **Remove the offset.** A raw channel sits around the middle of the ADC range (about 512). That offset has to go before anything else, or the envelope just measures the offset instead of the muscle.
3. **Envelope.** The signal is rectified (magnitude, since EMG swings both ways) and a 150 ms sliding RMS turns the bursts into a smooth level that rises and falls with effort.
4. **Threshold.** Each channel gets two switching points, learned from a short recording: one second relaxed, then a hard contraction. The channel switches on at 35% of the way from rest to maximum, and off again lower than that, so a signal sitting on the boundary does not chatter.
5. **Gesture.** Flexor on gives a fist, extensor on gives an open palm, both together give the two-finger pattern, neither gives rest. A decision has to hold for five frames before it counts.
6. **Servos.** Each gesture is a set of five angles, one per finger, and the servos move towards them a step at a time rather than snapping.

`docs/how-it-works.md` explains each of these in plain English, including the parts that are easy to get wrong.

## Run it

```bash
pip install -r requirements.txt
python3 simulate.py                      # calibrate, replay a scripted sequence, report agreement
python3 -m unittest discover -s tests     # 16 unit tests
```

`simulate.py` generates synthetic two-channel signals, calibrates thresholds from them, then replays a scripted sequence (rest, fist, rest, open palm, rest, two-finger, rest) and compares the debounced output with the script.

Last run here:

```
Calibration (raw ADC counts, 0-1023)
  flexor    offset  511.2  rest   5.2  max 146.8  on at  54.8  off at  30.0
  extensor  offset  511.7  rest   5.8  max 174.5  on at  64.8  off at  35.3

Frame agreement with the script: 93.7% of 2050 scored samples
```

Those numbers come from the synthetic signals in `simulate.py`. They are not measurements from the physical arm.

## Using it with the hardware

```python
from emg_arm.adc import Mcp3008
from emg_arm.controller import ArmController
from emg_arm.signal import calibrate

adc = Mcp3008(bus=0, device=0)
rest_flexor = [adc.read(0) for _ in range(200)]      # one second relaxed
max_flexor  = [adc.read(0) for _ in range(300)]      # then a hard contraction
# ... same for the extensor channel on ADC channel 1

controller = ArmController(
    calibrate(rest_flexor, max_flexor, window=30),
    calibrate(rest_extensor, max_extensor, window=30),
)
while True:
    gesture = controller.process(adc.read(0), adc.read(1))
```

The servo side here is a dry-run driver that records the angles it would send. Driving real servos means adding a driver with the same `write(angles)` method (pigpio or similar) and calibrating each finger's open and closed angles to the linkage.

## The setup this was written for

- Raspberry Pi 4B
- MCP3008 ADC over SPI, two EMG sensor channels on the forearm
- Five servos, one per finger, in a 3D-printed hand
- A custom PCB carrying the sensor connections

This repository holds the control logic. The board design, the CAD and the 3D printing are not in it, and neither are the calibration values from the physical build: those depend on the person, the electrode placement and the servos, and have to be measured again each time.

## What is in here

| Path | What it does |
| --- | --- |
| `emg_arm/signal.py` | offset removal, rectified sliding RMS, calibration, hysteresis |
| `emg_arm/gestures.py` | the two-channel decision table and the debouncer |
| `emg_arm/servo.py` | gesture to servo angles, eased movement, dry-run driver |
| `emg_arm/adc.py` | MCP3008 reader over SPI, plus a scripted source for tests |
| `emg_arm/controller.py` | the loop that ties it together |
| `simulate.py` | runs the whole pipeline on synthetic signals |
| `tests/` | unit tests for every piece |

## Notes

- The SPI backend (`spidev`) is imported only when `Mcp3008` is constructed, so everything else runs on a laptop with no hardware.
- Thresholds are per person. The 35% figure is a starting point, not a rule.
