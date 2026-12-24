"""
VDL2 ground stations: position, transmitter parameters, GSIF schedule and visibility.
"""
from dataclasses import dataclass

import numpy as np
from scipy.stats import norm, uniform

from .geo import R_EARTH, K_REFRACTION, geodetic_to_ecef, ground_distance


@dataclass
class GroundStation:
    name: str
    lat: float                    # true latitude [deg]
    lon: float                    # true longitude [deg]
    alt: float                    # terrain elevation [m]
    ptx_dbm: float = 44.0         # transmitted power [dBm] # TODO: Power is to be confirmed, most likely will not be known
    gtx_dbi: float = 2.15         # antenna gain [dBi] (vertical dipole, constant)
    freq_hz: float = 136.975e6    # VDL2 frequency channel [Hz]
    mast_m: float = 15.0          # antenna height above terrain [m]
    el_mask_deg: float = 1.0      # minimum elevation for line of sight [deg]
    gsif_period: float = 120.0    # GSIF broadcast period [s]
    gsif_jitter: tuple = (0.0, 5.0)   # Gaussian jitter of each GSIF time (mean, std) [s]

    @property # @property is the way of implementing a getter in python 
    def ecef(self):
        """Antenna position in ECEF [m]."""
        return geodetic_to_ecef(self.lat, self.lon, self.alt + self.mast_m)

    def gsif_times(self, t0, t1):
        """Times [s] at which this station broadcasts a GSIF between t0 and t1."""
        offset = uniform.rvs(0, self.gsif_period)   # random phase of the schedule
        t = t0 + offset + np.arange(0, t1 - t0, self.gsif_period)
        t = t + norm.rvs(*self.gsif_jitter, size=len(t))              # Gaussian jitter
        return np.sort(t[(t >= t0) & (t <= t1)])

    def elevation(self, lat, lon, alt):
        """
        Elevation angle [deg] of the balloon seen from the station, on an effective Earth of
        radius k*R (k = 4/3) that accounts for standard atmospheric refraction.
        """
        Re = K_REFRACTION * R_EARTH
        theta = ground_distance(self.lat, self.lon, lat, lon) / Re   # central angle [rad]
        r_station = Re + self.alt + self.mast_m
        r_balloon = Re + alt
        return np.degrees(np.arctan2(r_balloon * np.cos(theta) - r_station,
                                     r_balloon * np.sin(theta)))

    def visible(self, lat, lon, alt):
        """True where the balloon is above the station's radio horizon (works with arrays)."""
        return self.elevation(lat, lon, alt) > self.el_mask_deg


# ECHO's own station at Esrange 
# TODO: Power to be confirmed
ECHO_GS = GroundStation("ECHO_Esrange", 67.89, 21.11, 330.0, ptx_dbm=37.0)


def load_stations(path, **defaults):
    """
    Read stations from a CSV with at least the columns name, lat, lon, alt.
    Keyword arguments override GroundStation defaults for all stations (e.g. ptx_dbm=40).
    """
    d = np.genfromtxt(path, delimiter=',', names=True, dtype=None, encoding='utf-8')
    return [GroundStation(str(r['name']), float(r['lat']), float(r['lon']), float(r['alt']),
                          **defaults)
            for r in np.atleast_1d(d)]
