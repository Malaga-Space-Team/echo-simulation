# ECHO Simulation

Málaga Space Team · BEXUS cycle 18

## Algorithm deliverables

Each method has a Python implementation, a matching Jupyter report with executed figures and a regression test. The notebook imports the solver. Neither the solver nor the report requires the graphical interface.

| Method | Implementation | Technical report | Tests |
| --- | --- | --- | --- |
| RSSI least squares | [ls_solver.py](algorithms/ls_solver.py) | [ls.ipynb](notebooks/ls.ipynb) | [test_ls.py](tests/test_ls.py) |
| RSSI weighted least squares | [wls_solver.py](algorithms/wls_solver.py) | [wls.ipynb](notebooks/wls.ipynb) | [test_wls.py](tests/test_wls.py) |

The two reports share the [RSSI search](algorithms/rssi_core.py) and [sensor adapter](algorithms/rssi_adapter.py). The original [team notebook](notebooks/example.ipynb) introduces the shared simulator. The reports separate that integration check from the [controlled reference campaign](scripts/reference.py) used in ECHO-SW-TN-001. All results are synthetic.

## Reproduce the reports

Use Python 3.11+ from the repository root. Tested with Python 3.13 on Windows.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-notebooks.txt
python -m unittest discover -v
python -m scripts.render_notebooks
```

On Linux or macOS activate with `source .venv/bin/activate`. If PowerShell blocks activation, use `.venv\Scripts\python.exe` instead of `python`. For interactive editing, select the environment's Python kernel in VS Code or install JupyterLab in that environment.

The renderer executes each report in a fresh kernel. It writes HTML to `runs/reports/` without modifying source notebooks. Use `python -m scripts.render_notebooks wls --update` to refresh only the WLS notebook before review. The command without method names runs all directly under notebooks/ except example.ipynb. Generated run directories stay out of version control.

## Run scripts without Jupyter

Install only `requirements.txt` for the shared simulation and run the following command.

```shell
python -m scripts.simulate --seed 42 --stations ECHO_Esrange --out runs/first
```

## Where work belongs

| Path | Responsibility |
| --- | --- |
| [utils/](utils/) | Shared trajectory, geodesy, station and sensor models |
| [data/](data/) | Common input catalogue |
| [notebooks/example.ipynb](notebooks/example.ipynb) | Original walkthrough and exploratory analysis |
| [algorithms/](algorithms/) | One independent solver entry point per method |
| [scripts/simulate.py](scripts/simulate.py) | Shared CLI for the team sensor model, scoring and export |
| [studio/](studio/) | Optional visualisation and replay tools |
| [tests/](tests/) | Regression and integration tests |
| runs/ | Local output only, ignored by Git |

## Add a method

1. Create your own feature branch from the team's integration branch.
2. Copy [examples/solver_template.py](examples/solver_template.py) to `algorithms/aoa_solver.py` (replace aoa with your method). Use another module for helper code. No shared registry edit is needed.
3. Implement `solve(measurements)` and return [Estimate](algorithms/api.py). Keep plotting, file I/O and truth outside the solver.
4. Run `python -m scripts.simulate --methods ls wls aoa --seed 42 --out runs/comparison`. Omit --stations for ECHO plus the entire catalogue. Use a new output directory per run. See `python -m scripts.simulate --help` for discovered methods.
5. Copy [the notebook template](examples/notebook_template.ipynb) to `notebooks/aoa.ipynb`. Set METHOD to aoa, document assumptions, give the units, add a labelled figure, record rejections and interpret the results. Keep the implementation in the solver.
6. Add `tests/test_aoa.py`. Run `python -m unittest discover -v` and `python -m scripts.render_notebooks aoa --update`. Include the three files and an index entry in your PR.

For a method using only time, RSSI and GNSS, set the module-level literal `STUDIO = True` and restart Studio. It will appear under Positioning modules. Methods that need phase or IMU should use the CLI until Studio supports those channels. Studio's built-in LS and WLS also report fitted signal level. Both paths use [the same RSSI fit](algorithms/rssi_core.py).

## Measurement contract

The CLI passes read-only NumPy arrays for one station, ordered by decoded frame time. Values come from [simulate_measurements](utils/sensors.py). No reference coordinates or transmitter power are passed.

| Columns | Units |
| --- | --- |
| t | Mission seconds |
| ball_lat, ball_lon, ball_alt | WGS84 degrees and metres |
| rssi_dbm, sigma_db | Received power in dBm and assumed RSSI standard deviation in dB |
| dphi_rad | Wrapped inter-channel phase in radians, CLI only |
| roll, pitch, yaw | Degrees, CLI only |

Return `Estimate("candidate", latitude_deg, longitude_deg)` or a reason such as `Estimate("ambiguous")`. Empty histories are marked no_data by the CLI. This is a per-station batch contract. Streaming methods may process each history in order. Never share state between stations.

## Interpreting a run

- config.json records the seed, stations and generator settings. It contains reference data for analysis.
- station_NNN.npz stores measurements and the station name. Load with `numpy.load(path, allow_pickle=False)`.
- replay.csv contains the seven columns supported by Studio. No truth is embedded.
- results.csv records candidate status, elapsed host time and great-circle error in metres using utils.geo. Rejections have no error. Studio uses a ground chord for its synthetic presets. Compare methods within the same evaluation pipeline.

The current team noise model gives every frame the same sigma. LS and WLS then agree by construction. The original RSSI search assumes zero station height and a regional grid centred near 68°N, 21°E. Some catalogue stations lie outside it. Check edge and ambiguous outcomes and coverage before comparing errors. Host timings include cache effects and are not flight benchmarks.

## Optional visualisation

Run `python -m studio.display` or double-click Start-Studio.cmd. Choose **CSV replay** and select `runs/first/replay.csv`. The built-in presets are a separate engineering model. The CLI keeps full phase and attitude arrays in its station NPZ files.

See [the Studio guide](docs/mission.md) for flight profiles, hardware assumptions, mission budgets and subsystem extensions. Use only reviewed code. The nominal RSSI fixture remains available in examples/calibrated-00.csv for reproducibility.
