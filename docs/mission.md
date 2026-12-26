# ECHO Studio 0.4 | Mission simulator and integration guide

Launch Start-Studio.cmd from the extracted directory with Python 3.13 and Edge. The application uses a private loopback HTTP endpoint and opens a desktop browser window. No KubOS installation or internet service is needed. Leave Python running while the window is open. The local server exits after three minutes without requests.

## Operator workflow

- Select a preset and press Replay to calculate all received observations. Playback interpolates position between scheduled epochs for display. It never interpolates a missing RF sample. The final displayed epoch can precede landing by less than one reception period. Use the timeline, Space, arrow buttons, orbit drag, scroll zoom and expand view. The map uses Natural Earth 1:110m land data in an approximate local projection. Right-click on Map to edit transmitter position.
- Mission shows cumulative received frames, link state, pending traffic, estimated SSD writes and energy budget at the cursor. Open Bus to set power, throughput, link outage and background traffic. The RF gap in Trials removes reception independently. Subsystems shows the implementation plan and values at the cursor when opened.
- Positioning modules may be unchecked. Algorithms shows only registered estimators, candidate counts, conditional median and nearest-rank P95 error, host time and current result. The search grid is fixed relative to 68 N, 21 E and assumes zero station height. Clustering around launch is expected when a transmitter is near the launch site. Assess observability before accepting estimates.
- Campaign evaluates final received histories across seeds. Charts and subsystem budgets describe the final seed only. CPU and elapsed time are host observations. Save stores the draft JSON. Export run archives the completed configuration, results, observation CSV, track CSV, subsystem series aligned to track rows, implementation and HTML summary. An imported CSV is embedded in the configuration, including other stations. Review before sharing.
- CSV replay accepts station,time_s,lat_deg,lon_deg,h_m,rssi_db,sigma_db with one row per reception. Select one station. Time increases strictly per station. No reference coordinates, missed-frame history or attitude are inferred. Attitude zeros in track.csv are placeholders for this mode. Error remains blank. The associated bus estimates depend on operator assumptions. Choose a preset to return to simulation.
- Edit waypoints takes time_s,x_km,y_km,h_km,yaw_deg,roll_deg,pitch_deg. See examples/route.csv. Coordinates use the local parameterisation in ECHO-SW-TN-001. Routes override the analytic generator. Switching a historical profile to editable waypoints uses the table angles, initially zero, in place of its analytic attitude. Set these explicitly.

## Geometry and evidence

BX_User Manual_v8-3_4Dec26.pdf pp. 31–33 and 76–77 give 45 mm square extrusions, a 2000 × 690 mm frame and 645 mm uprights. The illustration uses 600 mm nominal frame height and 510 mm clear opening. Simplified rectangular sections, brackets, antenna supports, rings and mounting placement are illustrative. No individual team's exact slot has been assigned by this model.

ECHO_Selection_Workshop_final.pdf slides 8–14 and 21 show a custom 250 × 250 × 150 mm housing, central electronics, navigation, CM5, power supply, SDR and a pair of VHF antennas. Requirements v1.0 RD9–10 instead constrain mounting and footprint to 220 × 180 mm. Hardware defaults to this maximum footprint with provisional 150 mm height. Workshop switches the footprint to the original, oversized proposal. A 960 mm illustrative antenna baseline is below RD19's 1090 mm maximum. Strip clearance, loads, RF coupling and packaging are unverified. The exploded view indicates functional blocks. A CubeSat unit count and a final ECHO CAD assembly were not established. The carrier, antennas, balloon and descent canopy are schematic. Changing the hardware display does not recalculate RF gain or aerodynamic forces.

## Flight profiles and subsystem assumptions

The first three presets approximate manual figures 3-8 and 3-9 on pp. 25–26. Values are read from plots, not telemetry. Endpoint extensions, interpolation and the matching of ground range to time are assumptions. BX24 reaches approximately 26.5 km, BX26 covers approximately 325 km and BX23 reaches approximately 32 km. The latter is a historical stress case outside the current nominal 25–30 km range. These are not BX40 forecasts. Historical headings are synthetic, curved eastbound paths. Origin, 3 km east and 2 km south station offset, 0.34°/s yaw, oscillations, noise, 4% losses, gain variation, path loss exponent 2.1 and threshold are illustrative. A 120 s period comes from the workshop budget. Use real recordings for validation. The original Nominal and perturbation fixtures remain available for numerical regression.

Workshop slides 21 and 32 supply 19.2 W including margin, 64.72 kbit per two-channel event, 20 total stations, a two-minute period and 4.9 kbit/s of other streams. The simulator models one station explicitly and the other 19 as average traffic. Energy integrates constant budget power. Storage counts received event bits plus background traffic. The SSD limit is a utilisation denominator, not enforced write failure. The lossless queue drains at a selectable rate except during a configured outage. 25 kbit/s service, 64 GB storage and a ten-minute outage starting at 6000 s are test assumptions, not allocated resources. The model omits headers, retries, saturation, live transport and onboard command execution.

## Integration contracts

The frontend lives under studio/web/. Python studio/display.py handles local requests. studio/experiment.py owns replay, schema and export. studio/mission.py owns flight references, budgets and the implementation plan. algorithms/rssi_core.py contains the original solvers.

Use reviewed functions in studio/extensions.py. Restart after editing Python. register(methods,tracks,radios) adds algorithms, flight profiles and propagation models. A solver receives immutable synchronised observation rows, returning (status, point_xy_m, fitted_level_db). A successful status is candidate. A track returns x, y, h in km and yaw, roll, pitch in degrees given parameters, seconds and duration. A radio function returns mean RSSI in dB given parameters, pose and distance in metres.

Optional hook for additional diagnostic models

    def register_subsystems(modules):
        def counter(frames, parameters):
            return {'Scheduled epochs': list(range(1, len(frames)+1))}
        modules['Example'] = counter

Frames contain time_s, x_km, y_km, h_km, yaw_deg, roll_deg, pitch_deg, receive_status and cumulative receptions. Return a mapping of channel names to finite numeric series of matching length. Registered values appear under Subsystems and in subsystems.json. This contract covers diagnostics. Stateful flight services, raw IQ, phase, timed commands, navigation covariance and independent sensor clocks require further interfaces. Do not equate an entry in the plan with a verified implementation. Package external modules separately if required.

Run python -m unittest discover. Natural Earth ne_110m_land is public domain. Source https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_110m_land.geojson
