"""
MiniZinc Data Converter
========================
Converts supply chain problem files to MiniZinc .dzn format with:
- Pre-computed Dijkstra shortest path distances
- Pre-computed valid intersection locations
- Terrain data, costs, and capacities
- Port and store information
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from input_parser import load_problem_from_file
from supply_chain_optimizer import SupplyChainOptimizer


def compute_all_shortest_paths(optimizer):
    """Return shortest-path costs, omitting unreachable intersections."""
    return {
        (r, c): {
            position: cost for position, (cost, _) in optimizer.dijkstra(r, c).items()
        }
        for r in range(optimizer.intersection_rows)
        for c in range(optimizer.intersection_cols)
    }


def compute_setup_costs_and_capacities(optimizer, valid_intersections):
    """
    Compute setup cost and capacity for each valid intersection.

    Returns:
        setup_costs: list of setup costs for each valid location
        capacities: list of capacities for each valid location
    """
    setup_costs = []
    capacities = []

    for r, c in valid_intersections:
        setup_cost = optimizer.calculate_inventory_cost(r, c)
        capacity = optimizer.calculate_inventory_capacity(r, c)
        setup_costs.append(setup_cost)
        capacities.append(capacity)

    return setup_costs, capacities


def convert_to_dzn(problem_file, output_dzn):
    """
    Convert problem file to MiniZinc .dzn data file.

    Args:
        problem_file: Path to input problem file
        output_dzn: Path to output .dzn file
    """
    print(f"Converting {problem_file} to MiniZinc format...")

    # Parse problem file
    terrain_map, harbours, stores, terrain_costs, parameters = load_problem_from_file(problem_file)

    # Create optimizer to use its methods
    optimizer = SupplyChainOptimizer(
        terrain_map=terrain_map,
        harbours=harbours,
        stores=stores,
        terrain_costs=terrain_costs,
        params=parameters
    )

    print("  Finding valid intersections...")
    valid_intersections = optimizer.get_valid_inventory_locations()
    n_locations = len(valid_intersections)
    print(f"  Found {n_locations} valid intersection locations")

    print("  Computing setup costs and capacities...")
    setup_costs, capacities = compute_setup_costs_and_capacities(optimizer, valid_intersections)

    print("  Computing shortest path distances (this may take a while)...")
    all_distances = compute_all_shortest_paths(optimizer)

    # Prepare data for MiniZinc
    rows = optimizer.rows
    cols = optimizer.cols
    n_ports = len(optimizer.harbours)
    n_stores = len(optimizer.stores)
    min_facilities = optimizer.params.min_facilities
    max_facilities = optimizer.params.max_facilities
    min_distance = optimizer.params.min_distance_edges
    shortage_penalty = optimizer.params.shortage_penalty

    # Port supplies and store demands
    port_supplies = optimizer.harbours
    store_demands = optimizer.stores

    # Port and store positions
    port_positions = optimizer.port_positions
    store_positions = optimizer.store_positions

    # Create distance matrices for MiniZinc (1-indexed)
    # Distance from each port to each valid intersection
    port_to_location_dist = []
    for port_pos in port_positions:
        row = []
        for loc in valid_intersections:
            row.append(all_distances[port_pos].get(loc, -1))
        port_to_location_dist.append(row)

    # Distance from each valid intersection to each store
    location_to_store_dist = []
    for loc in valid_intersections:
        row = []
        for store_pos in store_positions:
            row.append(all_distances[loc].get(store_pos, -1))
        location_to_store_dist.append(row)

    # Manhattan distances for constraint checking
    # Between valid locations
    manhattan_between_locs = []
    for loc1 in valid_intersections:
        row = []
        for loc2 in valid_intersections:
            dist = abs(loc1[0] - loc2[0]) + abs(loc1[1] - loc2[1])
            row.append(dist)
        manhattan_between_locs.append(row)

    # From locations to ports
    manhattan_loc_to_port = []
    for loc in valid_intersections:
        row = []
        for port_pos in port_positions:
            dist = abs(loc[0] - port_pos[0]) + abs(loc[1] - port_pos[1])
            row.append(dist)
        manhattan_loc_to_port.append(row)

    # From locations to stores
    manhattan_loc_to_store = []
    for loc in valid_intersections:
        row = []
        for store_pos in store_positions:
            dist = abs(loc[0] - store_pos[0]) + abs(loc[1] - store_pos[1])
            row.append(dist)
        manhattan_loc_to_store.append(row)

    # Write .dzn file
    print(f"  Writing data to {output_dzn}...")
    os.makedirs(os.path.dirname(os.path.abspath(output_dzn)), exist_ok=True)
    with open(output_dzn, 'w', encoding='utf-8') as f:
        f.write("% MiniZinc Data File - Supply Chain Optimization\n")
        f.write(f"% Generated from: {problem_file}\n\n")

        # Grid dimensions
        f.write(f"rows = {rows};\n")
        f.write(f"cols = {cols};\n\n")

        # Number of entities
        f.write(f"n_ports = {n_ports};\n")
        f.write(f"n_stores = {n_stores};\n")
        f.write(f"n_locations = {n_locations};\n\n")

        # Facility constraints
        f.write(f"min_facilities = {min_facilities};\n")
        f.write(f"max_facilities = {max_facilities};\n")
        f.write(f"min_distance = {min_distance};\n\n")

        # Cost parameters
        f.write(f"shortage_penalty = {shortage_penalty};\n\n")

        # Port supplies
        f.write(f"port_supply = {port_supplies};\n\n")

        # Store demands
        f.write(f"store_demand = {store_demands};\n\n")

        # Setup costs for each valid location
        f.write(f"setup_cost = {setup_costs};\n\n")

        # Capacities for each valid location
        f.write(f"capacity = {capacities};\n\n")

        # Transport cost matrices
        f.write("% Transport costs from ports to locations\n")
        f.write("port_to_location_cost = [|\n")
        for i, row in enumerate(port_to_location_dist):
            f.write("  " + ", ".join(map(str, row)))
            if i < len(port_to_location_dist) - 1:
                f.write(" |\n")
            else:
                f.write("\n")
        f.write("|];\n\n")

        f.write("% Transport costs from locations to stores\n")
        f.write("location_to_store_cost = [|\n")
        for i, row in enumerate(location_to_store_dist):
            f.write("  " + ", ".join(map(str, row)))
            if i < len(location_to_store_dist) - 1:
                f.write(" |\n")
            else:
                f.write("\n")
        f.write("|];\n\n")

        # Manhattan distance matrices
        f.write("% Manhattan distances between locations (for constraints)\n")
        f.write("manhattan_between_locations = [|\n")
        for i, row in enumerate(manhattan_between_locs):
            f.write("  " + ", ".join(map(str, row)))
            if i < len(manhattan_between_locs) - 1:
                f.write(" |\n")
            else:
                f.write("\n")
        f.write("|];\n\n")

        f.write("% Manhattan distances from locations to ports\n")
        f.write("manhattan_location_to_port = [|\n")
        for i, row in enumerate(manhattan_loc_to_port):
            f.write("  " + ", ".join(map(str, row)))
            if i < len(manhattan_loc_to_port) - 1:
                f.write(" |\n")
            else:
                f.write("\n")
        f.write("|];\n\n")

        f.write("% Manhattan distances from locations to stores\n")
        f.write("manhattan_location_to_store = [|\n")
        for i, row in enumerate(manhattan_loc_to_store):
            f.write("  " + ", ".join(map(str, row)))
            if i < len(manhattan_loc_to_store) - 1:
                f.write(" |\n")
            else:
                f.write("\n")
        f.write("|];\n\n")

        # Valid location coordinates (for reference/visualization)
        f.write("% Valid intersection coordinates (row, col)\n")
        f.write("location_rows = [" + ", ".join(str(loc[0]) for loc in valid_intersections) + "];\n")
        f.write("location_cols = [" + ", ".join(str(loc[1]) for loc in valid_intersections) + "];\n")

    print(f"[OK] Data file created: {output_dzn}")
    print(f"  Valid locations: {n_locations}")
    print(f"  Ports: {n_ports}, Stores: {n_stores}")
    print(f"  Facility range: {min_facilities}-{max_facilities}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python convert_to_dzn.py <problem_file> [output_file]")
        print("Example: python convert_to_dzn.py ../problem_input.txt data/problem_input.dzn")
        sys.exit(1)

    problem_file = sys.argv[1]

    if len(sys.argv) >= 3:
        output_dzn = sys.argv[2]
    else:
        # Auto-generate output filename
        base_name = os.path.splitext(os.path.basename(problem_file))[0]
        output_dzn = os.path.join("data", f"{base_name}.dzn")

    convert_to_dzn(problem_file, output_dzn)
