"""
MiniZinc Solution Runner
=========================
Runs the MiniZinc solver and visualizes the resulting facility locations.

Usage:
    python run_minizinc.py <problem_file> [--solver gecode] [--time-limit 300]

Example:
    python run_minizinc.py ../problem_input.txt
    python run_minizinc.py ../problem_large_map.txt --time-limit 3600
"""

import sys
import os
import subprocess
import argparse
import json
import re
from datetime import datetime

# Add parent directory to path to import shared modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from input_parser import load_problem_from_file
from map_visualizer import MapVisualizer
import convert_to_dzn


def run_minizinc_solver(mzn_file, dzn_file, solver="gecode", time_limit=None):
    """
    Run MiniZinc solver on the model and data files.

    Args:
        mzn_file: Path to .mzn model file
        dzn_file: Path to .dzn data file
        solver: Solver to use (default: gecode)
        time_limit: Time limit in seconds (optional)

    Returns:
        dict: Solution data or None if no solution found
    """
    print(f"\nRunning MiniZinc solver ({solver})...")
    if time_limit:
        print(f"Time limit: {time_limit} seconds")

    # Build command - use full path on Windows
    minizinc_exe = "minizinc"
    # Try to find MiniZinc executable
    import shutil
    minizinc_path = shutil.which("minizinc")
    if minizinc_path:
        minizinc_exe = minizinc_path
    else:
        # Try common Windows location
        possible_path = r"C:\Program Files\MiniZinc\minizinc.exe"
        if os.path.exists(possible_path):
            minizinc_exe = possible_path

    cmd = [minizinc_exe, "--solver", solver, mzn_file, dzn_file]

    if time_limit:
        cmd.extend(["--time-limit", str(time_limit * 1000)])  # Convert to milliseconds

    # Add statistics
    cmd.extend(["--statistics"])

    print(f"Command: {' '.join(cmd)}\n")
    print("="*70)
    print("Solving... (this may take a while for large problems)")
    print("="*70)
    print()

    try:
        # Run MiniZinc with real-time output
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True
        )

        # Capture output
        output_lines = []
        for line in process.stdout:
            print(line, end='')
            output_lines.append(line)

        # Wait for completion
        process.wait(timeout=time_limit + 60 if time_limit else None)

        if process.returncode != 0:
            print(f"\nError running MiniZinc:")
            return None

        output = ''.join(output_lines)

        # Check if solution was found
        if "=====UNSATISFIABLE=====" in output or "=====UNKNOWN=====" in output:
            print("\n[!] No solution found or problem is unsatisfiable")
            return None

        # Parse solution from output
        solution = parse_minizinc_output(output)
        if solution["total_cost"] is None:
            return None

        return solution

    except subprocess.TimeoutExpired:
        print(f"\n[!] Solver timed out after {time_limit} seconds")
        return None
    except FileNotFoundError:
        print("\n[!] Error: MiniZinc not found. Please install MiniZinc and add it to PATH")
        print("    Download from: https://www.minizinc.org/")
        return None
    except Exception as e:
        print(f"\n[!] Error running solver: {e}")
        return None


def parse_minizinc_output(output):
    """
    Parse MiniZinc output to extract solution details.

    Args:
        output: Raw output from MiniZinc solver

    Returns:
        dict: Parsed solution data
    """
    solution = {
        'raw_output': output,
        'status': 'Optimal' if '==========' in output.splitlines() else 'Feasible',
        'locations': [],
        'total_cost': None,
        'setup_cost': None,
        'transport_cost': None,
        'shortage_cost': None,
        'statistics': {}
    }

    output = output.rsplit("===== SOLUTION =====", 1)[-1]

    # Extract costs
    cost_match = re.search(r'Total Cost: ([\d.]+)', output)
    if cost_match:
        solution['total_cost'] = float(cost_match.group(1))

    setup_match = re.search(r'Setup Cost: ([\d.]+)', output)
    if setup_match:
        solution['setup_cost'] = float(setup_match.group(1))

    transport_match = re.search(r'Transport Cost: ([\d.]+)', output)
    if transport_match:
        solution['transport_cost'] = float(transport_match.group(1))

    shortage_match = re.search(r'Shortage Cost: ([\d.]+)', output)
    if shortage_match:
        solution['shortage_cost'] = float(shortage_match.group(1))

    # Extract facility locations from Coordinates line
    # Format: Coordinates:\n[(1, 3), (1, 6), ...]
    coords_match = re.search(r'Coordinates:\s*\[(.*?)\]', output, re.DOTALL)
    if coords_match:
        coords_str = coords_match.group(1)
        # Parse tuples like (1, 3), (1, 6), etc.
        tuple_pattern = r'\((\d+),\s*(\d+)\)'
        for match in re.finditer(tuple_pattern, coords_str):
            row, col = int(match.group(1)), int(match.group(2))
            solution['locations'].append((row, col))

    # Extract statistics
    stats_pattern = r'%%%mzn-stat: (\w+)=([\d.]+)'
    for match in re.finditer(stats_pattern, output):
        stat_name = match.group(1)
        stat_value = match.group(2)
        solution['statistics'][stat_name] = stat_value

    return solution


def visualize_solution(solution, terrain_map, output_dir="outputs"):
    """
    Create a map of the selected facilities.

    Args:
        solution: Parsed solution from MiniZinc
        terrain_map: 2D list of terrain codes
        output_dir: Directory to save visualization
    """
    if not solution or not solution['locations']:
        print("\n[!] No solution to visualize")
        return

    print(f"\nCreating visualization...")

    # Create visualizer
    pictures_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "pictures")

    visualizer = MapVisualizer(terrain_map, pictures_dir=pictures_dir)

    # Create title
    title = f"{solution['status']} MiniZinc solution (cost: {solution['total_cost']:.0f})"

    # Output file
    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = os.path.join(output_dir, f"solution_{timestamp}.png")

    # Create map
    visualizer.create_map(
        inventory_locations=solution['locations'],
        title=title,
        output_file=output_file
    )

    print(f"[OK] Visualization saved to: {output_file}")


def save_solution_report(solution, problem_file, output_dir="outputs"):
    """
    Save detailed solution report to text file.

    Args:
        solution: Parsed solution from MiniZinc
        problem_file: Path to original problem file
        output_dir: Directory to save report
    """
    if not solution:
        return

    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_file = os.path.join(output_dir, f"solution_report_{timestamp}.txt")

    with open(report_file, 'w') as f:
        f.write("="*70 + "\n")
        f.write("MINIZINC SOLUTION REPORT\n")
        f.write("="*70 + "\n\n")

        f.write(f"Problem File: {problem_file}\n")
        f.write(f"Status: {solution['status']}\n")
        f.write(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")

        f.write("-"*70 + "\n")
        f.write("SOLUTION OUTPUT\n")
        f.write("-"*70 + "\n\n")

        f.write(solution['raw_output'])

        f.write("\n" + "-"*70 + "\n")
        f.write("SOLVER STATISTICS\n")
        f.write("-"*70 + "\n\n")

        for stat_name, stat_value in solution['statistics'].items():
            f.write(f"{stat_name}: {stat_value}\n")

    print(f"[OK] Solution report saved to: {report_file}")


def main():
    """Main entry point for MiniZinc solution runner."""

    # Available solvers
    available_solvers = [
        'gecode',          # Default - good for MIP
        'chuffed',         # Good for constraint programming
        'coin-bc',         # COIN-OR Branch and Cut
        'or-tools',        # Google OR-Tools CP-SAT
        'highs',           # HiGHS - fast LP/MIP solver
        'gecode.gist',     # Gecode with visualization
        'globalizer',      # Global constraint solver
        'findmus'          # Find minimal unsatisfiable subset
    ]

    parser = argparse.ArgumentParser(
        description="Run MiniZinc solver for supply chain optimization",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Available Solvers:
  gecode       - Default, good for MIP problems
  chuffed      - Lazy clause generation, often fast
  coin-bc      - COIN-OR Branch and Cut
  or-tools     - Google OR-Tools CP-SAT (very fast for some problems)
  highs        - HiGHS solver (fast LP/MIP)
  gecode.gist  - Gecode with search tree visualization
  globalizer   - Global constraint propagation
  findmus      - Find minimal unsatisfiable subset (for debugging)

Examples:
  python run_minizinc.py ../problem_input.txt
  python run_minizinc.py ../problem_large_map.txt --solver chuffed --time-limit 3600
  python run_minizinc.py ../problem_large_map.txt --solver or-tools --time-limit 1800
        """
    )

    parser.add_argument('problem_file', help='Path to problem input file (.txt)')
    parser.add_argument('--solver', default='coin-bc', choices=available_solvers,
                        help='MiniZinc solver to use (default: coin-bc)')
    parser.add_argument('--time-limit', type=int,
                        help='Time limit in seconds (no limit if not specified)')
    parser.add_argument('--no-viz', action='store_true',
                        help='Skip visualization generation')

    args = parser.parse_args()

    problem_file = args.problem_file

    if not os.path.exists(problem_file):
        print(f"Error: Problem file not found: {problem_file}")
        sys.exit(1)

    print("="*70)
    print("MINIZINC CAPACITATED MODEL")
    print("="*70)
    print(f"Problem: {problem_file}")
    print(f"Solver: {args.solver}")

    # Step 1: Convert problem to .dzn format
    base_name = os.path.splitext(os.path.basename(problem_file))[0]
    script_dir = os.path.dirname(os.path.abspath(__file__))
    dzn_file = os.path.join(script_dir, "data", f"{base_name}.dzn")

    print("\n" + "="*70)
    print("STEP 1: Converting problem to MiniZinc format")
    print("="*70)

    convert_to_dzn.convert_to_dzn(problem_file, dzn_file)

    # Step 2: Run MiniZinc solver
    print("\n" + "="*70)
    print("STEP 2: Running MiniZinc solver")
    print("="*70)

    mzn_file = os.path.join(script_dir, "supply_chain.mzn")
    solution = run_minizinc_solver(mzn_file, dzn_file, args.solver, args.time_limit)

    if not solution:
        print("\n[!] Failed to find solution")
        sys.exit(1)

    # Step 3: Visualize and save results
    print("\n" + "="*70)
    print("STEP 3: Saving results")
    print("="*70)

    # Parse problem data for visualization
    terrain_map, _, _, _, _ = load_problem_from_file(problem_file)

    # Save report
    save_solution_report(solution, problem_file)

    # Create visualization
    if not args.no_viz:
        visualize_solution(solution, terrain_map)

    print("\n" + "="*70)
    print("COMPLETED SUCCESSFULLY")
    print("="*70)
    print(f"\n{solution['status']} solution cost: {solution['total_cost']:.2f}")
    print(f"Number of Facilities: {len(solution['locations'])}")
    print(f"Facility Locations: {solution['locations']}")


if __name__ == "__main__":
    main()
