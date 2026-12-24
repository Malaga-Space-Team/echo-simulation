"""
Balloon trajectory and gondola attitude models (ground truth).

Every uncertain quantity is stored as a (mean, std) tuple and sampled directly with
scipy.stats.norm.rvs(mean, std, size=n).

Flight profile follows the BEXUS User Manual (v8.3):
  ascent ~5 m/s, float at 25-30 km for 1-3 h, parachute descent, ~200-300 km E-SE drift.
"""
from dataclasses import dataclass

import numpy as np
from scipy.stats import norm, uniform

from .geo import R_EARTH

ESRANGE = (67.89, 21.11, 330.0)   # approx. launch site (lat [deg], lon [deg], alt [m]) - data from: https://en-gb.topographic-map.com/map-qk2btj/Esrange-Space-Center/


@dataclass
class FlightProfile:
    """Parameters of a simulated BEXUS flight."""
    origin: tuple = ESRANGE                           # launch point (lat, lon, alt)
    v_ascent: tuple = (5.0, 0.5)                      # ascent rate (mean, std) [m/s], per step
    h_float: tuple = (28_000.0, 100.0)                # float altitude (mean, std) [m], per step
    t_float: float = 2 * 3600.0                       # float duration [s]
    v_descent: tuple = (8.0, 1.0)                     # descent rate (mean, std) [m/s], per step
    wind_speed: tuple = (15.0, 2.0)                   # drift speed (mean, std) [m/s], per step
    wind_heading: tuple = (100.0, 5.0)                # drift direction (mean, std) [deg from N, cw]
    dt: float = 10.0                                   # time step [s]


@dataclass
class Trajectory:
    """Balloon position over time (true or loaded from a real flight)."""
    t: np.ndarray      # time since launch [s]
    lat: np.ndarray    # latitude [deg]
    lon: np.ndarray    # longitude [deg]
    alt: np.ndarray    # altitude [m]
    phase: np.ndarray  # 0 = ascent, 1 = float, 2 = descent 

    def at(self, t):
        """Linearly interpolate (lat, lon, alt) at arbitrary time(s) t."""
        return (np.interp(t, self.t, self.lat),
                np.interp(t, self.t, self.lon),
                np.interp(t, self.t, self.alt))

class Balloon:
    """Generates a synthetic 3-phase trajectory (ascent, float, descent)."""

    def __init__(self, profile=None):
        self.p = profile or FlightProfile()

    def simulate(self):
        p = self.p
        lat0, lon0, h0 = p.origin
        h_float_mean = p.h_float[0]

        # === altitude calculation ===
        # --- ascent phase ---
        n_max = int(3 * (h_float_mean - h0) / (p.v_ascent[0] * p.dt))     # generous upper bound (maximum number of integration steps)
        h_up = h0 + np.cumsum(norm.rvs(*p.v_ascent, size=n_max) * p.dt)   # integrate ascent phase
        h_up = h_up[:np.argmax(h_up >= h_float_mean) + 1]                 # truncate results, discard any higher altitudes

        # --- float phase ---
        h_fl = norm.rvs(*p.h_float, size=int(p.t_float / p.dt))           # Calculate float phase position with deviations

        # --- descent phase ---
        n_max = int(3 * (h_float_mean - h0) / (p.v_descent[0] * p.dt))    # another generous upper bound
        h_dn = h_float_mean - np.cumsum(norm.rvs(*p.v_descent, size=n_max) * p.dt)
        h_dn = h_dn[:np.argmax(h_dn <= h0)]                               # truncate at Esrange altitude (330 m)

        alt = np.concatenate([[h0], h_up, h_fl, h_dn])                    # array containing the altitude of the balloon over the flight
        phase = np.concatenate([[0], np.zeros(len(h_up)), np.ones(len(h_fl)), np.full(len(h_dn), 2)])
        n = len(alt)
        t = np.arange(n) * p.dt

        # === horizontal position calculation ===
        w = norm.rvs(*p.wind_speed, size=n - 1)                       # wind [m/s]
        psi = np.radians(norm.rvs(*p.wind_heading, size=n - 1))       # wind direction  [rad]
        d_north = w * np.cos(psi) * p.dt                              # distance moved north [m] per step
        d_east = w * np.sin(psi) * p.dt                               # distance moved east [m] per step
        lat = lat0 + np.degrees(np.concatenate([[0], np.cumsum(d_north)]) / R_EARTH)
        lon = lon0 + np.degrees(np.concatenate([[0], np.cumsum(d_east / (R_EARTH * np.cos(np.radians(lat[:-1]))))]))

        return Trajectory(t, lat, lon, alt, phase.astype(int))


@dataclass
class AttitudeModel:
    """True gondola attitude: slow constant spin in yaw + Gaussian pendulum sway."""
    yaw0: float = None                    # initial yaw [deg]; None -> uniform in [0, 360)
    yaw_rate: float = 0.5                 # constant spin rate [deg/s] # TODO: Find a better way to model this
    roll: tuple = (0.0, 3.0)              # pendulum sway in roll (mean, std) [deg]
    pitch: tuple = (0.0, 3.0)             # pendulum sway in pitch (mean, std) [deg]

    def simulate(self, t):
        """Return an (N, 3) array with [roll, pitch, yaw] in degrees for each time in t."""
        yaw0 = uniform.rvs(0, 360) if self.yaw0 is None else self.yaw0
        yaw = yaw0 + self.yaw_rate * t   # unwrapped, so it can be interpolated
        roll = norm.rvs(*self.roll, size=len(t))
        pitch = norm.rvs(*self.pitch, size=len(t))
        return np.column_stack([roll, pitch, yaw])
