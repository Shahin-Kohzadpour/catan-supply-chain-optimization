"""
Main runner script for the Supply Chain Optimization project.
Use this script to solve different problem configurations.
"""

import argparse
import sys
import os

from supply_chain_optimizer import SupplyChainOptimizer, create_example_problem
from config import get_custom_configuration, get_small_test_problem, get_large_test_problem
from input_parser import load_problem_from_file


def run_solver(problem_name: str, terrain_map, harbours, stores, terrain_costs, params):
    """
    Run the optimizer for a given problem configuration.

    Args:
        problem_name: Name of the problem (for logging)
        terrain_map: The terrain grid
        harbours: Port supply quantities
        stores: Store demand quantities
        terrain_costs: Terrain cost configuration
        params: Problem parameters
    """
    print(f"\n{'='*70}")
    print(f"Running: {problem_name}")
    print(f"{'='*70}\n")

    # Create optimizer
    optimizer = SupplyChainOptimizer(
        terrain_map=terrain_map,
        harbours=harbours,
        stores=stores,
        terrain_costs=terrain_costs,
        params=params
    )

    # Solve the problem
    result = optimizer.solve(use_local_search=True)

    # Save log to file
    log_filename = f"solution_log_{problem_name.replace(' ', '_').replace('.', '')}.txt"
    with open(log_filename, 'w', encoding='utf-8') as f:
        f.write('\n'.join(result['log']))

    print(f"\n[OK] Solution log saved to {log_filename}")

    return result


def main():
    """Main function to run different problem configurations"""

    # Initialize argument parser
    parser = argparse.ArgumentParser(description="Supply Chain Optimization Solver")

    # Define arguments
    parser.add_argument(
        '-t', '--type',
        type=str,
        default='file',
        choices=['file', 'example', 'custom', 'small', 'large'],
        help="Type of problem to run (default: file)"
    )

    parser.add_argument(
        '-i', '--input',
        type=str,
        default='problem_large_map.txt',
        help="Path to input file (only used if type is 'file')"
    )

    args = parser.parse_args()

    problem_type = args.type.lower()
    config = None
    problem_name = ""

    # Select problem configuration
    if problem_type == 'file':
        input_file = args.input

        if not os.path.exists(input_file):
            print(f"Error: Input file '{input_file}' not found!")
            print("\nUsage example: python run_solver.py --input problem.txt")
            print("Or switch type:  python run_solver.py --type example")

            # Fallback logic if user specified 'file' but file is missing
            print("\nDefaulting to example problem...")
            config = create_example_problem()
            problem_name = "Example Problem (Fallback)"
        else:
            print(f"Loading problem from file: {input_file}")
            try:
                config = load_problem_from_file(input_file)
                problem_name = f"Problem from {os.path.basename(input_file)}"
            except Exception as e:
                print(f"Error loading file: {e}")
                print("\nDefaulting to example problem...")
                config = create_example_problem()
                problem_name = "Example Problem (Fallback)"

    elif problem_type == 'example':
        print("Loading EXAMPLE problem (from project document)...")
        config = create_example_problem()
        problem_name = "Example Problem"

    elif problem_type == 'custom':
        print("Loading CUSTOM problem (from config.py)...")
        config = get_custom_configuration()
        problem_name = "Custom Problem"

    elif problem_type == 'small':
        print("Loading SMALL test problem...")
        config = get_small_test_problem()
        problem_name = "Small Test Problem"

    elif problem_type == 'large':
        print("Loading LARGE test problem...")
        config = get_large_test_problem()
        problem_name = "Large Test Problem"

    # Run the solver if config was successfully loaded
    if config:
        result = run_solver(problem_name, *config)

        # Print summary
        print("\n" + "="*70)
        print("SUMMARY")
        print("="*70)
        print(f"Total Cost: {result['cost']:.2f}")
        print(f"Facilities: {len(result['solution'])}")
        print(f"Computation Time: {result['computation_time']:.3f} seconds")
        print(f"Demand Satisfaction: {100*result['details']['total_satisfied']/result['details']['total_demand']:.1f}%")
        print("="*70)
    else:
        print("Error: Could not load configuration.")


if __name__ == "__main__":
    main()
