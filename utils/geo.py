"""
Minimal geodesy helpers (WGS84 <-> ECEF <-> ENU).

Conventions
-----------
- Angles in degrees at the interface, radians internally.
- ECEF: Earth-Centred Earth-Fixed cartesian frame [m].
- ENU : local East-North-Up frame at a given (lat, lon).
- Body frame of the gondola: x forward (along the antenna baseline), y right, z down (FRD).
  Attitude angles: roll, pitch, yaw (yaw = heading of body x-axis, from North, clockwise).
"""
import numpy as np
from scipy.spatial.transform import Rotation

# WGS84 ellipsoid
A_WGS84 = 6378137.0                  # semi-major axis [m]
F_WGS84 = 1 / 298.257223563          # flattening
E2_WGS84 = F_WGS84 * (2 - F_WGS84)   # first eccentricity squared

R_EARTH = 6371000.0                  # mean Earth radius [m] (spherical approximations)
K_REFRACTION = 4 / 3                 # standard-atmosphere effective-Earth factor

# Constant matrix that converts a vector from NED to ENU (swap N/E, flip D)
_NED_TO_ENU = np.array([[0, 1, 0],
                        [1, 0, 0],
                        [0, 0, -1]], dtype=float)


def geodetic_to_ecef(lat, lon, h):
    """WGS84 geodetic (lat, lon [deg], h [m]) -> ECEF (..., 3) [m]. Works with arrays."""
    lat, lon = np.radians(lat), np.radians(lon)
    N = A_WGS84 / np.sqrt(1 - E2_WGS84 * np.sin(lat) ** 2)   # prime-vertical radius
    x = (N + h) * np.cos(lat) * np.cos(lon)
    y = (N + h) * np.cos(lat) * np.sin(lon)
    z = (N * (1 - E2_WGS84) + h) * np.sin(lat)
    return np.stack([x, y, z], axis=-1)


def ecef_to_enu_matrix(lat, lon):
    """Rotation matrix (..., 3, 3) that maps an ECEF vector to the local ENU frame at (lat, lon)."""
    la, lo = np.radians(lat), np.radians(lon)
    sla, cla, slo, clo = np.sin(la), np.cos(la), np.sin(lo), np.cos(lo)
    zero = np.zeros_like(sla)
    east = np.stack([-slo, clo, zero], axis=-1)
    north = np.stack([-sla * clo, -sla * slo, cla], axis=-1)
    up = np.stack([cla * clo, cla * slo, sla], axis=-1)
    return np.stack([east, north, up], axis=-2)


def ecef_to_enu(vec_ecef, lat, lon):
    """Rotate ECEF vector(s) (..., 3) into the ENU frame at (lat, lon)."""
    return np.einsum('...ij,...j->...i', ecef_to_enu_matrix(lat, lon), vec_ecef)


def R_body_to_enu(roll, pitch, yaw):
    """
    Rotation matrices (N, 3, 3) from gondola body frame (FRD) to ENU.
    Standard aerospace sequence: yaw (Z) -> pitch (Y) -> roll (X), giving body -> NED,
    then a constant NED -> ENU swap.
    """
    angles = np.stack(np.broadcast_arrays(yaw, pitch, roll), axis=-1)
    R_body_to_ned = Rotation.from_euler('ZYX', angles, degrees=True).as_matrix()
    return _NED_TO_ENU @ R_body_to_ned


def ground_distance(lat1, lon1, lat2, lon2):
    """Great-circle (haversine) distance [m] on a spherical Earth."""
    la1, lo1, la2, lo2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = (np.sin((la2 - la1) / 2) ** 2
         + np.cos(la1) * np.cos(la2) * np.sin((lo2 - lo1) / 2) ** 2)
    return 2 * R_EARTH * np.arcsin(np.sqrt(a))


def wrap_pi(angle):
    """Wrap angle(s) [rad] to (-pi, pi]."""
    return np.angle(np.exp(1j * angle))
