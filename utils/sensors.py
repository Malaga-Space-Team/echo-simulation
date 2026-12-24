"""
Measurement simulator: turns ground truth into what ECHO would actually record.

For every GSIF frame that is decoded we produce one row with:
  - RSSI [dBm]                         
  - phase difference between antennas  
  - balloon GNSS position              
  - gondola attitude from the IMU      
Ground truth is returned separately so algorithms never see it.
"""
from dataclasses import dataclass

import numpy as np
from scipy.stats import norm, multivariate_normal

from .geo import geodetic_to_ecef, ecef_to_enu, R_body_to_enu, wrap_pi, R_EARTH

C_LIGHT = 299_792_458.0   # speed of light [m/s]


def fspl_db(d, f):
    """Free-space path loss [dB] for distance d [m] and frequency f [Hz]."""
    return 20 * np.log10(d) + 20 * np.log10(f) - 147.55


@dataclass
class SensorConfig:
    """Measurement errors: Gaussian (mean, std) tuples, or (mean, cov) for the 3D GNSS error.
    A non-zero mean models a bias."""
    # --- RF front-end ---
    grx_dbi: float = 2.15                     # balloon antenna gain [dBi] (constant)
    rssi_error_db: tuple = (0.0, 2.0)         # shadowing / multipath / calibration on RSSI [dB]
    noise_floor_dbm: float = -124.0           # kTB + NF over 25 kHz [dBm]
    snr_min_db: float = 10.0                  # minimum SNR to decode a frame [dB]
    # --- interferometer (AoA) ---
    baseline_m: float = 0.875                 # distance between the two antennas [m]
    phase_error_rad: tuple = (0.0, 0.05)      # phase-difference error [rad] (~3 deg)
    # --- balloon navigation sensors ---
    gnss_error: tuple = ([0.0, 0.0, 0.0],                   # GNSS error mean (E, N, U) [m]
                         np.diag([2.5, 2.5, 5.0]) ** 2)     # GNSS error covariance [m^2]
    roll_error: tuple = (0.0, 1.0)            # IMU roll error [deg]
    pitch_error: tuple = (0.0, 1.0)           # IMU pitch error [deg]
    yaw_error: tuple = (0.0, 5.0)             # IMU yaw error [deg] (weak point: no magnetometer)


def _empty_station(gs):
    """Measurement / truth dicts for a station that is never decoded."""
    e = np.empty(0)
    meas = dict(t=e, rssi_dbm=e, dphi_rad=e, ball_lat=e, ball_lon=e, ball_alt=e,
                roll=e, pitch=e, yaw=e)
    truth = dict(lat=gs.lat, lon=gs.lon, alt=gs.alt + gs.mast_m, ptx_dbm=gs.ptx_dbm,
                 freq_hz=gs.freq_hz, dist=e, u_enu=np.empty((0, 3)))
    return meas, truth


def simulate_measurements(traj, att, stations, cfg=None):
    """
    Parameters
    ----------
    traj     : Trajectory  - true balloon trajectory
    att      : (N, 3) array - true [roll, pitch, yaw] in deg, sampled at traj.t
    stations : list of GroundStation
    cfg      : SensorConfig

    Returns
    -------
    meas  : dict name -> dict of per-frame arrays 
    truth : dict name -> dict with the true station position and per-frame geometry
    """
    cfg = cfg or SensorConfig()
    meas, truth = {}, {}

    for gs in stations:
        # 1) Frame times
        t = gs.gsif_times(traj.t[0], traj.t[-1])
        lat, lon, alt = traj.at(t)
        los = gs.visible(lat, lon, alt)
        t, lat, lon, alt = t[los], lat[los], lon[los], alt[los]
        n = len(t)
        if n == 0:                                                   # never in view
            meas[gs.name], truth[gs.name] = _empty_station(gs)
            continue

        # 2) Geometry
        r_ecef = gs.ecef - geodetic_to_ecef(lat, lon, alt)          # (n, 3)
        dist = np.linalg.norm(r_ecef, axis=-1)                       # slant range [m]
        u_enu = ecef_to_enu(r_ecef / dist[:, None], lat, lon)        # (n, 3) unit vectors

        # 3) RSSI: link budget; drop frames below the SNR threshold
        prx = (gs.ptx_dbm + gs.gtx_dbi + cfg.grx_dbi - fspl_db(dist, gs.freq_hz)
               + norm.rvs(*cfg.rssi_error_db, size=n))
        decoded = prx - cfg.noise_floor_dbm > cfg.snr_min_db

        # 4) Phase difference: dphi = k * (b . u) + noise, with b the distance between the antennas
        roll, pitch, yaw = (np.interp(t, traj.t, att[:, i]) for i in range(3))
        R = R_body_to_enu(roll, pitch, yaw)                          # (n, 3, 3)
        b_enu = R @ np.array([cfg.baseline_m, 0.0, 0.0])             # baseline along body x
        k = 2 * np.pi * gs.freq_hz / C_LIGHT                         # wavenumber [rad/m]
        dphi = wrap_pi(k * np.sum(b_enu * u_enu, axis=-1)
                       + norm.rvs(*cfg.phase_error_rad, size=n))

        # 5) Balloon telemetry (GNSS + IMU)
        e_enu = multivariate_normal.rvs(*cfg.gnss_error, size=n).reshape(n, 3)   # (n, 3) [m]
        m_to_deg = np.degrees(1 / R_EARTH)
        gnss_lat = lat + e_enu[:, 1] * m_to_deg
        gnss_lon = lon + e_enu[:, 0] * m_to_deg / np.cos(np.radians(lat))
        gnss_alt = alt + e_enu[:, 2]
        imu_roll = roll + norm.rvs(*cfg.roll_error, size=n)
        imu_pitch = pitch + norm.rvs(*cfg.pitch_error, size=n)
        imu_yaw = (yaw + norm.rvs(*cfg.yaw_error, size=n)) % 360

        # 6) Keep decoded frames only
        ok = decoded
        meas[gs.name] = dict(t=t[ok], rssi_dbm=prx[ok], dphi_rad=dphi[ok],
                             ball_lat=gnss_lat[ok], ball_lon=gnss_lon[ok], ball_alt=gnss_alt[ok],
                             roll=imu_roll[ok], pitch=imu_pitch[ok], yaw=imu_yaw[ok])
        truth[gs.name] = dict(lat=gs.lat, lon=gs.lon, alt=gs.alt + gs.mast_m,
                              ptx_dbm=gs.ptx_dbm, freq_hz=gs.freq_hz,
                              dist=dist[ok], u_enu=u_enu[ok])
    return meas, truth
