"""
Run MiniZinc solver for Part 3 (Assignment-Based Model).

This script:
1. Converts problem instance to .dzn format
2. Runs MiniZinc solver with the Part 3 model
3. Parses and displays results
4. Creates visualizations
"""

import os
import sys
import subprocess
import argparse
import ast
from datetime import datetime

# Add parent directory to path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from input_parser import load_problem_from_file
from map_visualizer import MapVisualizer
import convert_to_dzn_part3


def run_minizinc(mzn_file, dzn_file, solver='cp-sat', time_limit=300):
    """
    Run MiniZinc solver on the model and data files.

    Args:
        mzn_file: Path to .mzn model file
        dzn_file: Path to .dzn data file
        solver: Solver to use (default: 'cp-sat' for OR-Tools)
        time_limit: Time limit in seconds

    Returns:
        Solver output as string, or None if failed
    """
    try:
        # Build command
        cmd = [
            'minizinc',
            '--solver', solver,
            mzn_file,
            dzn_file,
            '--statistics',
            '--time-limit', str(time_limit * 1000)  # Convert to milliseconds
        ]

        print(f"\nRunning MiniZinc solver ({solver})...")
        print(f"Time limit: {time_limit} seconds")
        print(f"Command: {' '.join(cmd)}")
        print("=" * 70)
        print("Solving... (this may take a while for large problems)")
        print("=" * 70)
        print()

        # Run with streaming output
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
            bufsize=1  # Line-buffered for real-time output (compatible with universal_newlines)
        )

        output_lines = []
        solution_found = False
        try:
            while True:
                line = process.stdout.readline()
                if not line and process.poll() is not None:
                    break
                if line:
                    print(line.rstrip())
                    output_lines.append(line)

                    # Detect when a solution is found
                    if 'Total Cost:' in line and not solution_found:
                        solution_found = True
                        print("\n" + "="*70)
                        print("✓ SOLUTION FOUND! (Solver continues searching for improvements...)")
                        print("  Press Ctrl+C anytime to stop and use this solution")
                        print("="*70 + "\n")

                    # Detect optimality proof
                    if line.strip() == '==========':
                        print("\n" + "="*70)
                        print("✓ SEARCH COMPLETE - Optimality proven")
                        print("="*70 + "\n")
        except KeyboardInterrupt:
            process.terminate()
            print("\n" + "="*70)
            print("⚠ INTERRUPTED BY USER")
            if solution_found:
                print("  Using best solution found before interruption")
            else:
                print("  No solution found before interruption")
            print("="*70 + "\n")
            if not solution_found:
                return None

        process.wait()
        output = ''.join(output_lines)

        if process.returncode != 0 and not solution_found:
            print(f"\n[ERROR] MiniZinc solver failed with return code {process.returncode}")
            return None

        return output

    except FileNotFoundError:
        print("[ERROR] MiniZinc not found. Please install MiniZinc and add it to PATH.")
        print("  Download from: https://www.minizinc.org/")
        return None
    except Exception as e:
        print(f"[ERROR] {e}")
        import traceback
        traceback.print_exc()
        return None


def parse_solution_part3(output):
    """
    Parse MiniZinc output for Part 3 solution.

    Returns:
        Dictionary with solution details, or None if no solution found
    """
    if not output or 'UNSATISFIABLE' in output:
        return None

    # Allow parsing even if UNKNOWN status (solver may still provide a solution)
    lines = output.split('\n')
    solution = {'status': 'Optimal' if '==========' in output.splitlines() else 'Feasible'}

    try:
        # Parse solution values
        for i, line in enumerate(lines):
            line = line.strip()
            if not line: continue

            if 'Total Cost:' in line:
                solution['total_cost'] = float(line.split(':')[1].strip())
            elif 'Setup Cost:' in line and 'Setup Costs:' not in line:
                solution['setup_cost'] = int(line.split(':')[1].strip())
            elif 'Transport Cost:' in line:
                solution['transport_cost'] = int(line.split(':')[1].strip())
            elif 'Shortage Cost:' in line:
                solution['shortage_cost'] = float(line.split(':')[1].strip())
            elif 'Number of Facilities:' in line:
                solution['num_facilities'] = int(line.split(':')[1].strip())

            # Handle list fields which might be on same line or next line
            elif 'Facility Locations:' in line:
                parts = line.split(':', 1)
                if len(parts) > 1 and parts[1].strip():
                    solution['facility_locations'] = ast.literal_eval(parts[1].strip())
                elif i + 1 < len(lines):
                    solution['facility_locations'] = ast.literal_eval(lines[i + 1].strip())

            elif 'Setup Costs:' in line:
                parts = line.split(':', 1)
                if len(parts) > 1 and parts[1].strip():
                    solution['setup_costs'] = ast.literal_eval(parts[1].strip())
                elif i + 1 < len(lines):
                    solution['setup_costs'] = ast.literal_eval(lines[i + 1].strip())

            elif 'Port Assignments' in line:
                parts = line.split(':', 1)
                if len(parts) > 1 and parts[1].strip():
                    solution['port_assignments'] = ast.literal_eval(parts[1].strip())
                elif i + 1 < len(lines):
                    solution['port_assignments'] = ast.literal_eval(lines[i + 1].strip())

            elif 'Store Assignments' in line:
                parts = line.split(':', 1)
                if len(parts) > 1 and parts[1].strip():
                    solution['store_assignments'] = ast.literal_eval(parts[1].strip())
                elif i + 1 < len(lines):
                    solution['store_assignments'] = ast.literal_eval(lines[i + 1].strip())

            elif 'Store Shortages:' in line:
                parts = line.split(':', 1)
                if len(parts) > 1 and parts[1].strip():
                    solution['shortages'] = ast.literal_eval(parts[1].strip())
                elif i + 1 < len(lines):
                    solution['shortages'] = ast.literal_eval(lines[i + 1].strip())

        return solution if 'total_cost' in solution else None

    except Exception as e:
        print(f"[ERROR] Failed to parse solution: {e}")
        import traceback
        traceback.print_exc()
        return None


def save_solution_report(solution, problem_file, output_dir='outputs'):
    """Save solution report to text file."""
    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_file = os.path.join(output_dir, f"solution_report_part3_{timestamp}.txt")

    with open(report_file, 'w') as f:
        f.write("=" * 70 + "\n")
        f.write("PART 3: SUPPLY CHAIN OPTIMIZATION - ASSIGNMENT MODEL\n")
        f.write("=" * 70 + "\n\n")
        f.write(f"Problem: {problem_file}\n")
        f.write(f"Status: {solution['status']}\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

        f.write("SOLUTION SUMMARY\n")
        f.write("-" * 70 + "\n")
        f.write(f"Total Cost: {solution['total_cost']:.2f}\n")
        f.write(f"  - Setup Cost: {solution['setup_cost']}\n")
        f.write(f"  - Transport Cost: {solution['transport_cost']}\n")
        f.write(f"  - Shortage Penalty: {solution['shortage_cost']:.2f}\n\n")

        f.write(f"Number of Facilities: {solution['num_facilities']}\n")
        f.write(f"Facility Locations: {solution['facility_locations']}\n")
        f.write(f"Setup Costs: {solution['setup_costs']}\n\n")

        f.write("ASSIGNMENTS\n")
        f.write("-" * 70 + "\n")
        f.write(f"Port Assignments (port -> facility):\n")
        for p, i in solution['port_assignments']:
            f.write(f"  Port {p} -> Facility {i}\n")
        f.write(f"\nStore Assignments (store <- facility):\n")
        for s, i in solution['store_assignments']:
            f.write(f"  Store {s} <- Facility {i}\n")

        f.write(f"\nStore Shortages: {solution['shortages']}\n")
        f.write(f"Total Shortage: {sum(solution['shortages'])} units\n")

    print(f"[OK] Solution report saved to: {report_file}")
    return report_file


def visualize_solution_part3(solution, problem_file, output_dir='outputs'):
    """Create visualization of Part 3 solution."""
    print("Creating visualization...")

    # Load problem data
    terrain_map, harbours, stores, terrain_costs, parameters = load_problem_from_file(problem_file)

    # Create optimizer to get valid intersections
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from supply_chain_optimizer import SupplyChainOptimizer

    optimizer = SupplyChainOptimizer(
        terrain_map, harbours, stores,
        terrain_costs,
        parameters
    )

    # Use optimizer's built-in method for consistency
    valid_intersections = optimizer.get_valid_inventory_locations()

    # Map facility IDs to coordinates
    facility_coords = [valid_intersections[loc_id - 1] for loc_id in solution['facility_locations']]

    # Create visualizer
    visualizer = MapVisualizer(terrain_map)

    # Convert facility coordinates to set of (r, c) tuples
    facility_set = set(facility_coords)

    # Create visualization
    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = os.path.join(output_dir, f"solution_part3_{timestamp}.png")

    title = f"Part 3 Solution - {solution['num_facilities']} Facilities - Cost: {solution['total_cost']:.0f}"
    visualizer.create_map(
        inventory_locations=facility_set,
        title=title,
        output_file=output_file
    )

    print(f"[OK] Visualization saved to: {output_file}")
    return output_file


def main():
    parser = argparse.ArgumentParser(description='Run MiniZinc solver for Part 3')
    parser.add_argument('problem_file', help='Path to problem input file')
    parser.add_argument('--solver', default='cp-sat',
                       help='MiniZinc solver to use (default: cp-sat for OR-Tools)')
    parser.add_argument('--time-limit', type=int, default=300,
                       help='Time limit in seconds (default: 300)')
    parser.add_argument('--skip-viz', action='store_true',
                       help='Skip visualization generation')

    args = parser.parse_args()

    print("=" * 70)
    print("MINIZINC SINGLE-ASSIGNMENT MODEL")
    print("=" * 70)
    print(f"Problem: {args.problem_file}")
    print(f"Solver: {args.solver}")
    print()

    # Step 1: Convert to .dzn format
    print("=" * 70)
    print("STEP 1: Converting problem to MiniZinc format")
    print("=" * 70)
    try:
        dzn_file = convert_to_dzn_part3.convert_to_dzn_part3(args.problem_file)
    except Exception as e:
        print(f"[ERROR] Conversion failed: {e}")
        import traceback
        traceback.print_exc()
        return 1

    # Step 2: Run MiniZinc solver
    print("\n" + "=" * 70)
    print("STEP 2: Running MiniZinc solver")
    print("=" * 70)

    script_dir = os.path.dirname(os.path.abspath(__file__))
    mzn_file = os.path.join(script_dir, 'supply_chain_part3.mzn')

    output = run_minizinc(mzn_file, dzn_file, args.solver, args.time_limit)

    if not output:
        print("\n[ERROR] No solution found or solver failed")
        return 1

    # Step 3: Parse and save results
    print("\n" + "=" * 70)
    print("STEP 3: Saving results")
    print("=" * 70)

    solution = parse_solution_part3(output)

    if not solution:
        if '=====UNSATISFIABLE=====' in output:
            print("No feasible assignment exists for this instance.")
        elif '=====UNKNOWN=====' in output:
            print("No feasible assignment was found within the time limit.")
        else:
            print("[ERROR] Could not parse solution from output")
        return 1

    # Save report
    save_solution_report(solution, args.problem_file)

    # Create visualization
    if not args.skip_viz:
        try:
            viz_file = visualize_solution_part3(solution, args.problem_file)
        except Exception as e:
            print(f"[WARNING] Visualization failed: {e}")

    # Print summary
    print("\n" + "=" * 70)
    print("COMPLETED SUCCESSFULLY")
    print("=" * 70)
    print(f"\n{solution['status']} solution cost: {solution['total_cost']:.2f}")
    print(f"Number of Facilities: {solution['num_facilities']}")
    print(f"Total Shortage: {sum(solution['shortages'])} units")

    return 0


if __name__ == '__main__':
    sys.exit(main())
