"""Control logic for a two-channel EMG-driven robotic hand.

Pipeline: MCP3008 samples -> rectified sliding RMS envelope -> calibrated
threshold per channel -> gesture decision -> servo angles.
"""

__version__ = "0.1.0"
