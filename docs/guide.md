# ECHO Simulation · Team quick start

## 1. Set up once

Run these commands from the repository root with Python 3.11+ (tested with 3.13).

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m scripts.check_solver ls
```

On Linux or macOS activate with `source .venv/bin/activate`. If PowerShell blocks activation, use `.venv\Scripts\python.exe` instead of `python`. Jupyter is optional. For notebooks install `python -m pip install -r requirements-notebooks.txt` and select this environment in VS Code or your Jupyter client.

## 2. Add a positioning algorithm

Each developer owns one file in algorithms/. scripts/ contains shared commands. **Studio discovers implementations at startup.** It does not generate an implementation or load a notebook.

| File or setting | Command line | Studio |
| --- | --- | --- |
| algorithms/demo_solver.py with STUDIO = True | demo | demo under Positioning modules |
| Same file with STUDIO = False or no flag | demo | Hidden |
| scripts/demo.py or notebooks/demo.ipynb | No automatic registration | Hidden |

Use lowercase names with underscores. Only run code reviewed by the team. Avoid work at module import time. The flag must be a literal top-level assignment. LS and WLS retain uppercase display labels for existing scenarios.

### Try it in five minutes

1. On your feature branch copy [the template](../examples/solver_template.py) to `algorithms/recent_ls_solver.py`.
2. Replace its contents with this example. It exercises the integration using the 32 most recent frames.

```python
from algorithms.api import Estimate
from algorithms.ls_solver import solve as least_squares

STUDIO = True

def solve(measurements):
    if len(measurements["t"]) < 8:
        return Estimate("warmup")
    return least_squares({key: values[-32:] for key, values in measurements.items()})
```

3. Run these commands from the root.

```shell
python -m scripts.check_solver recent_ls
python -m scripts.simulate --methods ls wls recent_ls --seed 42 --stations ECHO_Esrange --out runs/demo
python -m studio.display
```

4. Expand **Positioning modules** on the left. Select **recent_ls**, keep **LS** for comparison and click **Replay**. Open **Algorithms** below the timeline. Use **Campaign** to compare final histories across seeds.
5. For the exact observations from the CLI, open **CSV replay** and select `runs/demo/replay.csv`. Select the station. The CSV omits reference coordinates, so positions are unscored. Open `runs/demo/results.csv` for errors computed against the simulator truth.
6. Replace the example with your method. Add a test under tests/ and run `python -m unittest discover -v`. Copy [the notebook example](../examples/notebook_template.ipynb) to notebooks/ if useful. Change METHOD to the filename prefix. Keep the implementation in Python.

**After edits**, stop the Python process with Ctrl+C in the terminal and start it again. Refreshing the browser alone does not reload Python. Existing scenarios retain their selected methods. Check the box explicitly. The same command works on Windows through Start-Studio.cmd.

## 3. Measurement and result contract

The runner passes a read-only mapping of equal-length NumPy arrays for one station. One row represents one decoded frame. Truth is kept outside the solver.

| Key | Unit | CLI | Studio positioning input |
| --- | --- | --- | --- |
| t | Mission seconds | Yes | Yes |
| ball_lat, ball_lon, ball_alt | WGS84 degrees, degrees, metres | Yes | Yes |
| rssi_dbm, sigma_db | Received power in dBm, uncertainty in dB | Yes | Yes |
| dphi_rad | Phase difference in radians | Yes | No |
| roll, pitch, yaw | Degrees | Yes | No |

Use **STUDIO = False** for an AoA or hybrid solver that requires phase or IMU. The CLI supplies those arrays from [utils/sensors.py](../utils/sensors.py). Displayed synthetic attitude is not part of the current Studio solver interface. Never substitute zeros for missing measurements.

Return [Estimate](../algorithms/api.py) with a status. Use `Estimate("candidate", lat_deg, lon_deg)` for a position or `Estimate("warmup")` and `Estimate("ambiguous")` for rejected histories. An optional level_db records a fitted signal level. Never return local X/Y as latitude and longitude.

CLI evaluates a final history. Studio Replay calls solve repeatedly with growing histories or a fixed sample window. Campaign evaluates the final window per seed. Start from the provided history each time. Do not retain state across stations or trials. Empty histories can be marked no_data by the runner.

## 4. Use the existing tools

- **CLI** — omit --stations for the whole catalogue. Choose a new --out folder each time. Each run stores settings, station NPZ arrays, results and replay data. Output under runs/ is ignored by Git.
- **Studio** — choose a preset, edit Flight, Radio, Trials or Bus and press Replay. The Mission panel works without solvers. Save stores draft settings. Export run archives the completed scenario, CSVs, subsystem data and replay source. Imported observations are included. Review them before sharing.
- **Scenario inputs** — [route.csv](../examples/route.csv) is a waypoint example in seconds, local km and degrees. [calibrated-00.csv](../examples/calibrated-00.csv) is a replay fixture. The seven-column replay header is station,time_s,lat_deg,lon_deg,h_m,rssi_db,sigma_db. Time increases strictly per station.
- **Other team models** — trajectory and radio hooks live in [studio/extensions.py](../studio/extensions.py). For a new budget diagnostic implement register_subsystems(modules) there. Register a callback taking frames and parameters and returning a mapping of channel labels to numeric series, one value per scheduled frame. These hooks are separate from solver discovery.

## 5. Troubleshooting

| Symptom | Check |
| --- | --- |
| Missing in CLI | Run python -m scripts.simulate --help. Use algorithms/name_solver.py with a valid identifier and no leading underscore. |
| Missing in Studio | Verify STUDIO = True, syntax and restart. Run python -m scripts.check_solver name. |
| Visible but fails | Check imports, input keys, short histories and the Estimate return type. The template returns not_implemented until replaced. |
| LS and WLS match | The team generator uses constant sigma. Use the Studio bad-calibration fixture to vary uncertainty. |
| No position | Inspect no_data, warmup, ambiguous, axis_track or edge. The current RSSI search assumes zero station height and a regional grid around 68°N, 21°E. |
| Different errors | The team generator and Studio presets differ. Use identical input rows. The CLI scores great-circle distance and Studio synthetic runs use a ground chord. |

The historical profiles approximate BEXUS User Manual v8.3 figures 3-8 and 3-9. Headings, noise and antenna behaviour are synthetic. The hardware view is schematic. The map uses public-domain [Natural Earth land polygons](https://github.com/nvkelso/natural-earth-vector/blob/master/geojson/ne_110m_land.geojson).

## Inspect the ECHO payload

Open **Gondola** for ESCARGO with the Rev B stack or **PC/104** for the stack alone. Use **Focus ECHO** to inspect the proposed central mount. The 6 mm tray sits on the lower cross rails. Its dimensions and placement are provisional. The miniature flight icon uses a simplified enclosure. Follow attitude applies the replay angles to the inspection camera and is unavailable for CSV. Position and angles follow the interpolated clock. RF, solver and bus readings use the timestamp marked SAMPLE without interpolating across outages. Drag to rotate, scroll to zoom or use the arrow keys with the canvas focused. Use the expand button for a larger workspace. Select a board and scrub the replay timeline. The panel follows the last completed run, including the last seed of a campaign.

| Board | What to check |
| --- | --- |
| SDR | Compare RF status and received count across a dropout. Missing samples have no RSSI. |
| Sensors | Inspect local position, altitude and simulated attitude. CSV replay lacks attitude. |
| CM5 | Check storage, E-link queue and solver status. Campaigns only evaluate the final observation window. |
| Power | Compare the system power setting and cumulative energy across runs. |

CSV replay combines imported observations with modelled bus channels. Energy and storage values are system estimates. The PC/104 concept comes from the team's ECHO_3D.html Rev B. Its prelaunch and flight heat figures are fixed design references. Changing the enclosure, foam, copper links or separation affects the view only. Verify placement against KiCad before mechanical integration.

To extend the inspector, register a function in `MODULES` in [mission.py](../studio/mission.py). Return a dictionary of named channels with units and one finite number per frame. Add the module name to the relevant `channels` array in [payload.js](../studio/web/payload.js) (0 Power, 1 CM5, 2 Sensors, 3 SDR). Restart Studio and check the first and last samples and an RF outage. Geometry is loaded on demand from `studio/assets/pc104.json`. Preserve the board group order when revising the model.
