# Traffic scenarios

Every (scenario, seed) pair has its own route file: `simulation/routes/<scenario>_seed<N>.rou.xml`
(3x3 adds `_grid3`). Demand is inserted from 0 to 3600 s.

```powershell
python simulation\make_scenarios.py --scenario all --seed 1-25,101-105 --grid 2
```

| Scenario | Demand (veh/h) | `-p` (s between departures) | Vehicles |
|---|---|---|---|
| low | 720 | 5 | 720 |
| normal | 1200 | 3 | 1200 |
| high | 2400 | 1.5 | 2400 |
| peak | 4800 | 0.75 | 4800 |
| morning_peak | 600, 1500, 2400, 2400, 1500, 600 (10-min slices) | 6, 2.4, 1.5, 1.5, 2.4, 6 | 1500 |
| sudden_surge | 1200, with 4800 from minute 25 to 35 | 3; 0.75 during the surge | 1800 |
| imbalance | 1500, 75 % entering from the west | 2.4 | 1500 |

All scenarios except `imbalance` use `randomTrips.py` with `--fringe-factor 10`. This favours
boundary roads but does not force them: about 91 % of trips start on the boundary.

`imbalance` is built by `make_scenarios.py` itself: exactly 1125 of 1500 trips start on the two
west entry roads, the other 375 start on the north, east and south entry roads. All its trips
end on an exit road.