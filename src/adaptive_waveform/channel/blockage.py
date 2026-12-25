# Author: Rajib Dash
"""Sudden blockage: the average signal strength changes while a device is connected.

The grid channels keep their average strength. Here it drops within a few slots, for
example when a vehicle enters the path, and returns later.
"""

import numpy as np


def blockage_loss_db(times_ms, start_ms, blockage):
    """Extra loss at each time: a linear fall in dB, a flat part and a linear return."""
    fall = blockage.transition_ms
    end_ms = start_ms + blockage.duration_ms
    # np.interp keeps the first and last value outside the given points, so 0 dB
    return np.interp(times_ms, [start_ms, start_ms + fall, end_ms, end_ms + fall],
                     [0.0, blockage.depth_db, blockage.depth_db, 0.0])
