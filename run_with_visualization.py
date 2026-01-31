"""
Run supply chain optimizer with visual map generation for each iteration.
"""

import os
import sys
from supply_chain_optimizer import SupplyChainOptimizer
from input_parser import InputFileParser
from map_visualizer import visualize_solution_progress


def main():
    # Get input file from command line or use default
    if len(sys.argv) > 1:
        input_file = sys.argv[1]
    else:
        input_file = "problem_large_map.txt"

    print(f"Loading problem from: {input_file}")
    print("=" * 80)

    # Parse input file
    parser = InputFileParser(input_file)
    try:
        terrain_map, harbours, stores, terrain_costs, params = parser.parse()
    except Exception as e:
        print(f"Error parsing input file: {e}")
        return 1

    # Calculate supply and demand
    supply_capacity = sum(harbours)
    demand = sum(stores)

    # Display problem parameters
    print("\nProblem Parameters:")
    print(f"  Grid size: {len(terrain_map)} x {len(terrain_map[0])}")
    print(f"  Supply capacity: {supply_capacity}")
    print(f"  Total demand: {demand}")
    print(f"  Shortage penalty: {params.shortage_penalty}")
    print(f"  Number of harbours: {len(harbours)}")
    print(f"  Number of stores: {len(stores)}")
    print(f"  Min facilities: {params.min_facilities}")
    print(f"  Max facilities: {params.max_facilities}")
    print(f"  Min distance (edges): {params.min_distance_edges}")
    print()

    # Create optimizer
    print("Initializing optimizer...")
    optimizer = SupplyChainOptimizer(
        terrain_map=terrain_map,
        harbours=harbours,
        stores=stores,
        terrain_costs=terrain_costs,
        params=params
    )

    # Get pictures directory
    pictures_dir = os.path.join(os.path.dirname(input_file), "pictures")
    if not os.path.exists(pictures_dir):
        pictures_dir = "pictures"

    if not os.path.exists(pictures_dir):
        print(f"Warning: Pictures directory not found at '{pictures_dir}'")
        print("Please ensure terrain images are available.")
        return 1

    print(f"Using pictures directory: {pictures_dir}")

    # Create output directory
    output_dir = "iteration_maps"
    os.makedirs(output_dir, exist_ok=True)

    # Create visualizer
    from map_visualizer import MapVisualizer
    visualizer = MapVisualizer(terrain_map, pictures_dir=pictures_dir)

    def generate_flow_analysis(optimizer, inventories, cost, description, iteration_num):
        """Generate flow analysis text for an iteration"""
        # Calculate cost and get flow details
        _, details = optimizer.calculate_total_cost(inventories)

        lines = []
        lines.append("="*70)
        lines.append(f"ITERATION {iteration_num}: {description}")
        lines.append(f"Total Cost: {cost:.2f}")
        lines.append(f"Setup Cost: {details['setup_cost']:.2f}")
        lines.append(f"Transport Cost: {details['transport_cost']:.2f}")
        lines.append(f"Shortage Cost: {details['shortage_cost']:.2f}")
        lines.append("="*70)
        lines.append("")
        lines.append("DETAILED FLOW ANALYSIS")
        lines.append("="*70)
        lines.append("")

        # Port to Inventory flows
        lines.append("--- FLOWS FROM PORTS TO INVENTORIES ---")
        lines.append("")
        port_to_inv = details['port_to_inventory_flows']
        for port_idx in sorted(port_to_inv.keys()):
            if port_idx in port_to_inv and port_to_inv[port_idx]:
                port_pos = optimizer.port_positions[port_idx]
                lines.append(f"Port {port_idx} at {port_pos} (Supply: {optimizer.harbours[port_idx]}):")
                total_shipped = 0
                for inv_loc, amount in sorted(port_to_inv[port_idx].items()):
                    lines.append(f"  -> Inventory {inv_loc}: {amount} units")
                    total_shipped += amount
                lines.append(f"  Total shipped: {total_shipped} units")
                lines.append("")

        # Inventory to Store flows
        lines.append("--- FLOWS FROM INVENTORIES TO STORES ---")
        lines.append("")
        inv_to_store = details['inventory_to_store_flows']
        for inv_loc in sorted(inventories):
            if inv_loc in inv_to_store and inv_to_store[inv_loc]:
                capacity = optimizer.calculate_inventory_capacity(inv_loc[0], inv_loc[1])
                lines.append(f"Inventory {inv_loc} (Capacity: {capacity}):")

                # Calculate total received from ports
                total_received = sum(
                    amount for port_flows in port_to_inv.values()
                    for loc, amount in port_flows.items() if loc == inv_loc
                )
                lines.append(f"  Received from ports: {total_received} units")

                total_shipped = 0
                for store_idx, amount in sorted(inv_to_store[inv_loc].items()):
                    store_pos = optimizer.store_positions[store_idx]
                    lines.append(f"  -> Store {store_idx} at {store_pos} (Demand: {optimizer.stores[store_idx]}): {amount} units")
                    total_shipped += amount
                lines.append(f"  Total shipped to stores: {total_shipped} units")
                lines.append("")

        # Store demand satisfaction
        lines.append("--- STORE DEMAND SATISFACTION ---")
        for store_idx in range(len(optimizer.stores)):
            demand = optimizer.stores[store_idx]
            if demand > 0:
                store_pos = optimizer.store_positions[store_idx]
                total_received = sum(
                    amount for inv_flows in inv_to_store.values()
                    for idx, amount in inv_flows.items() if idx == store_idx
                )
                shortage = demand - total_received
                satisfaction = (total_received / demand * 100) if demand > 0 else 0
                status = "[OK]" if shortage == 0 else "[X]"
                lines.append(f"{status} Store {store_idx} at {store_pos}: {total_received}/{demand} units ({satisfaction:.1f}% satisfied, shortage: {shortage})")

        lines.append("")
        lines.append("="*70)

        return "\n".join(lines)

    # Iteration counter
    iteration_count = [0]  # Use list to allow modification in callback

    # Define callback for real-time visualization
    def save_iteration_map(iteration, inventories, cost, description):
        """Callback to save map after each iteration"""
        iteration_num = iteration_count[0]

        title = f"Iteration {iteration_num}: {description} (Cost: {cost:.0f})"
        filename = os.path.join(output_dir, f"iteration_{iteration_num:03d}.png")

        print(f"  -> Saving iteration {iteration_num}: {description}")
        visualizer.create_map(
            inventory_locations=inventories,
            title=title,
            output_file=filename
        )

        # Generate and save flow analysis
        flow_filename = os.path.join(output_dir, f"iteration_{iteration_num:03d}_flows.txt")
        flow_text = generate_flow_analysis(optimizer, inventories, cost, description, iteration_num)
        with open(flow_filename, 'w', encoding='utf-8') as f:
            f.write(flow_text)

        iteration_count[0] += 1

    # Solve the problem with real-time visualization
    print("Solving with real-time visualization...")
    print(f"Maps will be saved to '{output_dir}' after each iteration")
    print("=" * 80)
    solution = optimizer.solve(use_local_search=True, iteration_callback=save_iteration_map)

    # Calculate supply and demand for display
    supply_capacity = sum(harbours)
    demand = sum(stores)
    demand_satisfied = supply_capacity - solution.get('shortage', 0)
    demand_satisfaction_rate = (demand_satisfied / demand * 100) if demand > 0 else 0

    # Display results
    print("\n" + "=" * 80)
    print("SOLUTION RESULTS")
    print("=" * 80)
    print(f"Number of facilities: {len(solution['solution'])}")
    print(f"Total cost: {solution['cost']:.2f}")
    print(f"  Setup cost: {solution['details']['setup_cost']:.2f}")
    print(f"  Transport cost: {solution['details']['transport_cost']:.2f}")
    print(f"  Shortage cost: {solution['details']['shortage_cost']:.2f}")
    print(f"Demand satisfied: {solution['details']['total_satisfied']:.0f} / {solution['details']['total_demand']:.0f} ({solution['details']['total_satisfied']/solution['details']['total_demand']*100:.1f}%)")
    print(f"Solve time: {solution['computation_time']:.2f} seconds")
    print(f"\nFacility locations:")
    for i, loc in enumerate(sorted(solution['solution']), 1):
        print(f"  {i}. {loc}")

    # Save final solution map
    print("\n" + "=" * 80)
    print("SAVING FINAL SOLUTION MAP")
    print("=" * 80)

    final_file = os.path.join(output_dir, "final_solution.png")
    visualizer.create_map(
        inventory_locations=solution['solution'],
        title=f"Final Solution (Cost: {solution['cost']:.0f})",
        output_file=final_file
    )

    print("\n" + "=" * 80)
    print(f"[OK] Visualization complete! {iteration_count[0]} iteration maps + final solution saved to '{output_dir}'")
    print("=" * 80)

    return 0


if __name__ == "__main__":
    sys.exit(main())
