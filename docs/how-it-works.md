# How it works, in plain English

The short version you can say out loud: *two sensors on the forearm pick up the electrical activity of the muscles that close and open the hand; the code smooths those signals, decides which movement is being attempted, and moves five servos to match.*

## Why the signal needs work first

A muscle contraction produces a tiny electrical signal on the skin, a few millivolts, and it looks like noise: it swings above and below zero and it is never tidy. Two things have to happen before it is useful.

**Remove the offset.** The ADC reports a number between 0 and 1023, and a relaxed muscle sits around the middle, about 512. If you take an average of the raw numbers you get 512 whether the muscle is working or not, because the offset swamps everything. Subtracting the resting level first is the step that makes the rest of the pipeline mean anything. This is the mistake that catches people out: the envelope looks plausible, but it barely moves when the muscle does.

**Rectify, then smooth.** Taking the magnitude of the signal turns the swings into a single positive number that grows with effort. A sliding RMS over about 150 ms then gives a level that rises quickly when the muscle fires and falls when it relaxes. Short window: responsive but jittery. Long window: smooth but slow. 150 ms was the balance here.

## Why two thresholds, not one

If a channel switches on and off at the same level, a signal resting right on that level flickers, and the hand twitches with it. So each channel has an on level and a lower off level. Once it is on it stays on until the signal falls well below the level that started it. That is hysteresis, and it is the same trick a thermostat uses.

A second guard sits on top: a new decision has to repeat for five frames before it counts. Together they stop single noisy samples from moving the hand.

## Why calibrate per person

The size of the signal depends on how much muscle and fat sit between the electrode and the muscle, on exactly where the electrode is stuck, and on how hard the person contracts. A fixed threshold that works for one person on one day fails for the next. So the code records one second relaxed and one hard contraction, and puts the switch 35% of the way up that range. That number is a starting point: raise it if the hand moves on its own, lower it if a light contraction is missed.

## Why the servos move gradually

Servos take time to travel. Sending a jump from 0 to 170 degrees makes them buzz, draw current and fight the linkage. Moving in steps of at most 12 degrees per frame gets there in about a tenth of a second and looks like a hand closing rather than a mechanism snapping.

## What was hard about it

- **Sensor placement.** Which muscles to read, and where to put the electrodes to separate the movements, took studying the extensor and flexor groups rather than trial and error with the arm.
- **The thumb.** Getting the thumb to behave was the hardest part of the hand. A thumb only has a short range of useful motion compared with a finger, so it needs its own limits rather than sharing the fingers' angles; that is general to any hand of this kind, and it is why the thumb has its own entry in the angle table here.
- **Interference.** An EMG channel picks up more than muscle: movement artefact when the leads shift, and mains hum. The usual fixes are short, well-secured leads and a good reference electrode. This code leans on the envelope and hysteresis rather than heavy filtering, which is a deliberate trade: filtering adds lag, and lag makes the hand feel disconnected.
- **Two channels, four gestures.** With one sensor per muscle group, "both active" is a real state and has to be given a meaning; here it is the two-finger pattern.
