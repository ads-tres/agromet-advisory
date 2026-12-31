# Data

Scripts that download data, and where it came from. The downloaded files go into `data/raw/`, which stays out of Git.

| Script | What it gets |
|---|---|
| `fetch_boundaries.py` | Woreda boundaries for the whole country |

Rainfall is read by `manage.py load_rainfall` and `load_rainfall_normals`. They keep the pieces they've read in `data/raw/chirps/`, so a second run is quick.

## Where the data came from

<!-- boundaries:start -->
- **Woreda boundaries:** not downloaded yet. The app uses made-up shapes until then.
<!-- boundaries:end -->
- **Rainfall:** [CHIRPS v3](https://chc.ucsb.edu/data/chirps3), Climate Hazards Center, UC Santa Barbara. Licence: CC BY 4.0. Cite doi:10.15780/G2JQ0P.
- **Forecast for the demo:** [Open-Meteo](https://open-meteo.com/). Licence: CC BY 4.0, free for non-commercial use.
