"""
Convert problem instance to MiniZinc format for Part 3 (Assignment-Based Model).

This script generates a .dzn data file with:
- Binary assignment structure (port/store → facility)
- Pre-computed distance matrices using Dijkstra
- Setup costs for valid intersection locations
- Flow conservation parameters
"""

import os
import sys

# Add parent directory to path to import modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from supply_chain_optimizer import SupplyChainOptimizer
from input_parser import load_problem_from_file


def convert_to_dzn_part3(problem_file, output_file=None):
    """
    Convert problem instance to MiniZinc .dzn format for Part 3.

    Args:
        problem_file: Path to input problem file
        output_file: Optional output .dzn file path

    Returns:
        Path to generated .dzn file
    """
    print(f"Converting {problem_file} to MiniZinc format (Part 3)...")

    # Load problem data
    terrain_map, harbours, stores, terrain_costs, parameters = load_problem_from_file(problem_file)

    # Create optimizer instance
    optimizer = SupplyChainOptimizer(
        terrain_map,
        harbours,
        stores,
        terrain_costs,
        parameters
    )

    # Find valid intersections using optimizer's built-in method
    print("  Finding valid intersections...")
    valid_intersections = optimizer.get_valid_inventory_locations()

    if not valid_intersections:
        raise ValueError("No valid intersection locations found!")

    print(f"  Found {len(valid_intersections)} valid intersection locations")

    n_locations = len(valid_intersections)
    n_ports = len(harbours)
    n_stores = len(stores)

    # Setup costs for each valid location
    print("  Computing setup costs...")
    setup_costs = []
    for r, c in valid_intersections:
        adjacent_terrains = optimizer.get_adjacent_terrains(r, c)
        cost = sum(optimizer.terrain_costs.setup_costs.get(t, 0) for t in adjacent_terrains)
        setup_costs.append(int(cost))

    # Port supplies and store demands
    port_supplies = harbours
    store_demands = stores

    # Pre-compute all distances using Dijkstra
    print("  Computing shortest path distances (this may take a while)...")
    all_distances = {}

    # Compute distances from all ports
    for port_pos in optimizer.port_positions:
        distances_dict = optimizer.dijkstra(*port_pos)
        # Extract just the cost (first element of tuple)
        all_distances[port_pos] = {pos: cost for pos, (cost, _) in distances_dict.items()}

    # Compute distances from all valid intersections
    for loc in valid_intersections:
        if loc not in all_distances:
            distances_dict = optimizer.dijkstra(*loc)
            all_distances[loc] = {pos: cost for pos, (cost, _) in distances_dict.items()}

    # Pre-compute distance matrices
    print("  Computing distance matrices...")

    # Port to location distances
    port_to_location_cost = []
    port_to_location_manhattan = []
    for p_idx, port_pos in enumerate(optimizer.port_positions):
        port_costs = []
        port_manhattan = []
        for loc in valid_intersections:
            cost = all_distances.get(port_pos, {}).get(loc, -1)
            port_costs.append(int(cost))
            # Manhattan distance
            manhattan = abs(port_pos[0] - loc[0]) + abs(port_pos[1] - loc[1])
            port_manhattan.append(manhattan)
        port_to_location_cost.append(port_costs)
        port_to_location_manhattan.append(port_manhattan)

    # Location to store distances
    location_to_store_cost = []
    location_to_store_manhattan = []
    for loc in valid_intersections:
        loc_costs = []
        loc_manhattan = []
        for s_idx, store_pos in enumerate(optimizer.store_positions):
            cost = all_distances.get(loc, {}).get(store_pos, -1)
            loc_costs.append(int(cost))
            # Manhattan distance
            manhattan = abs(loc[0] - store_pos[0]) + abs(loc[1] - store_pos[1])
            loc_manhattan.append(manhattan)
        location_to_store_cost.append(loc_costs)
        location_to_store_manhattan.append(loc_manhattan)

    # Location to location Manhattan distances
    location_manhattan = []
    for loc1 in valid_intersections:
        loc1_distances = []
        for loc2 in valid_intersections:
            manhattan = abs(loc1[0] - loc2[0]) + abs(loc1[1] - loc2[1])
            loc1_distances.append(manhattan)
        location_manhattan.append(loc1_distances)

    # Validate matrix dimensions
    print("  Validating matrix dimensions...")
    assert len(port_to_location_cost) == n_ports, f"Port-to-location matrix rows: expected {n_ports}, got {len(port_to_location_cost)}"
    assert all(len(row) == n_locations for row in port_to_location_cost), "Port-to-location matrix has inconsistent column count"
    assert len(location_to_store_cost) == n_locations, f"Location-to-store matrix rows: expected {n_locations}, got {len(location_to_store_cost)}"
    assert all(len(row) == n_stores for row in location_to_store_cost), "Location-to-store matrix has inconsistent column count"
    assert len(location_manhattan) == n_locations, f"Location-manhattan matrix rows: expected {n_locations}, got {len(location_manhattan)}"
    assert all(len(row) == n_locations for row in location_manhattan), "Location-manhattan matrix has inconsistent column count"
    print("  ✓ All matrices validated successfully")

    # Write .dzn file
    if output_file is None:
        script_dir = os.path.dirname(os.path.abspath(__file__))
        base_name = os.path.splitext(os.path.basename(problem_file))[0]
        output_file = os.path.join(script_dir, 'data', f'{base_name}.dzn')

    print(f"  Writing data to {output_file}...")

    # Ensure output directory exists
    os.makedirs(os.path.dirname(output_file), exist_ok=True)

    with open(output_file, 'w', encoding='utf-8') as f:
        # Problem dimensions
        f.write(f"n_locations = {n_locations};\n")
        f.write(f"n_ports = {n_ports};\n")
        f.write(f"n_stores = {n_stores};\n")
        f.write(f"min_facilities = {parameters.min_facilities};\n")
        f.write(f"max_facilities = {parameters.max_facilities};\n")
        f.write(f"min_distance = {parameters.min_distance_edges};\n\n")

        # Port supplies and store demands
        f.write(f"port_supply = {port_supplies};\n")
        f.write(f"store_demand = {store_demands};\n\n")

        # Setup costs (no capacity in Part 3)
        f.write(f"setup_cost = {setup_costs};\n")
        f.write(f"shortage_penalty = {parameters.shortage_penalty};\n\n")

        # Distance matrices
        f.write("% Port to location distances (shortest paths)\n")
        f.write("port_to_location_cost = [|\n")
        for i, costs in enumerate(port_to_location_cost):
            f.write(f"  {', '.join(map(str, costs))}")
            if i < len(port_to_location_cost) - 1:
                f.write(" |\n")
            else:
                f.write("\n")
        f.write("|];\n\n")

        f.write("% Location to store distances (shortest paths)\n")
        f.write("location_to_store_cost = [|\n")
        for i, costs in enumerate(location_to_store_cost):
            f.write(f"  {', '.join(map(str, costs))}")
            if i < len(location_to_store_cost) - 1:
                f.write(" |\n")
            else:
                f.write("\n")
        f.write("|];\n\n")

        # Manhattan distance matrices
        f.write("% Manhattan distances for constraint checking\n")
        f.write("location_manhattan = [|\n")
        for i, distances in enumerate(location_manhattan):
            f.write(f"  {', '.join(map(str, distances))}")
            if i < len(location_manhattan) - 1:
                f.write(" |\n")
            else:
                f.write("\n")
        f.write("|];\n\n")

        f.write("port_to_location_manhattan = [|\n")
        for i, distances in enumerate(port_to_location_manhattan):
            f.write(f"  {', '.join(map(str, distances))}")
            if i < len(port_to_location_manhattan) - 1:
                f.write(" |\n")
            else:
                f.write("\n")
        f.write("|];\n\n")

        f.write("location_to_store_manhattan = [|\n")
        for i, distances in enumerate(location_to_store_manhattan):
            f.write(f"  {', '.join(map(str, distances))}")
            if i < len(location_to_store_manhattan) - 1:
                f.write(" |\n")
            else:
                f.write("\n")
        f.write("|];\n")

    print(f"[OK] Data file created: {output_file}")
    print(f"  Valid locations: {n_locations}")
    print(f"  Ports: {n_ports}, Stores: {n_stores}")
    print(f"  Facility range: {parameters.min_facilities}-{parameters.max_facilities}")

    return output_file


if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python convert_to_dzn_part3.py <problem_file> [output_file]")
        sys.exit(1)

    problem_file = sys.argv[1]
    output_file = sys.argv[2] if len(sys.argv) > 2 else None

    try:
        dzn_file = convert_to_dzn_part3(problem_file, output_file)
        print(f"\n✓ Conversion successful!")
        print(f"  Output: {dzn_file}")
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
