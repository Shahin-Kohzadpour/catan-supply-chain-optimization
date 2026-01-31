# CATAN Supply-Chain Network Optimization

Course project for **Fundamentals of Operations Research**, 1st Semester 2025–26.

Choose warehouse locations and route goods from ports through warehouses to retail stores on a terrain grid. The objective combines facility opening costs, transportation costs, and penalties for unmet demand. The network allows movement along the shared edges of cells with different terrain types.

[Read the original assignment brief (PDF)](docs/OR_Project_Fall2025.pdf)

## Methods

- **Python heuristic.** Dijkstra's algorithm computes terrain-weighted routes. A greedy facility score combines capacity, opening cost, and access to supply and demand. Local search tries to remove, add, or swap facilities.
- **Capacitated MiniZinc model.** Integer shipment quantities link binary facility decisions to port supply, warehouse capacity, flow balance, and store demand.
- **Single-assignment MiniZinc model.** The bonus formulation assigns each supplier and customer to one open facility and removes warehouse capacity limits.

## Results

| Instance | Method | Total cost | Demand served | Facilities | Output |
| --- | --- | ---: | ---: | ---: | --- |
| 20 × 30 map | Python heuristic | 15,843,950 | 730 / 1,370 | 10 | [Run log](results/heuristic-large-map.txt) |
| 20 × 30 map | Capacitated MiniZinc, proven optimal | 15,731,500 | 730 / 1,370 | 8 | [Solver report](results/capacitated-large-map.txt) |
| 4 × 8 demo | Single-assignment MiniZinc, proven optimal | 23,400 | 40 / 40 | 1 | [Solver report](results/bonus-demo.txt) · [Map](results/bonus-demo-facility.png) |

![Terrain grid showing the eight facilities selected by the capacitated MiniZinc model](results/large-map-facilities.png)

The 20 × 30 instance is [infeasible under single assignment](results/bonus-large-map.txt). Several positive-supply ports cannot reach any candidate facility, and the bonus model requires each supplier to send its full supply to its assigned facility. The 4 × 8 demo provides a feasible instance for that formulation.

## Run locally

Run from the repository root with Python 3.10 or later. The heuristic uses the Python standard library. The MiniZinc commands require MiniZinc on your PATH with COIN-BC and CP-SAT available. Install Pillow for the map-rendering scripts and MiniZinc runners. The commands below were tested with Python 3.13 and MiniZinc 2.9.4.

```bash
python -m pip install -r requirements.txt
python -X utf8 run_solver.py --input examples/bonus_demo.txt
python -X utf8 minizinc_solution/run_minizinc.py problem_large_map.txt --solver coin-bc --time-limit 90
python -X utf8 minizinc_solution_part3/run_minizinc_part3.py examples/bonus_demo.txt --solver cp-sat --time-limit 30
```

To reproduce the large-map heuristic, pass `--input problem_large_map.txt` to `run_solver.py`. Use [the input template](input_template.txt) for custom instances. Each of the two boundary vectors contains one entry per intersection row, including zeros for unused positions.

## Model assumptions

The implementation measures facility separation by Manhattan distance and screens candidates against both port and store positions. The assignment describes separation in path edges from ports and other facilities. The implementation also excludes intersections surrounded by four cells of the same terrain type. These choices affect which facility locations are eligible.

## Authors

[Shahin Kohzadpour](https://github.com/Shahin-Kohzadpour) and [Aryan Nouri](https://github.com/AryanBL)
