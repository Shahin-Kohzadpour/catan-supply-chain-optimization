"""
Input file parser for Supply Chain Network Optimization.
Reads problem configuration from text files.
"""

from supply_chain_optimizer import Terrain, TerrainCosts, ProblemParameters
from typing import Tuple, List, Dict
import csv
import os


class InputFileParser:
    """Parser for reading problem configuration from text files"""

    def __init__(self, filename: str):
        """
        Initialize parser with input file.

        Args:
            filename: Path to input text file
        """
        self.filename = filename
        self.terrain_name_map = {
            'City': Terrain.CITY,
            'Mountain': Terrain.MOUNTAIN,
            'Grassland': Terrain.GRASSLAND,
            'Forest': Terrain.FOREST,
            'Desert': Terrain.DESERT,
            'Swamp': Terrain.SWAMP
        }

    @staticmethod
    def load_map_from_csv(csv_filename: str) -> List[List[int]]:
        """
        Load terrain map from a CSV file.

        Args:
            csv_filename: Path to CSV file containing terrain codes

        Returns:
            2D list of terrain codes
        """
        terrain_map = []
        with open(csv_filename, 'r') as f:
            reader = csv.reader(f)
            for row in reader:
                terrain_map.append([int(cell.strip()) for cell in row if cell.strip()])
        return terrain_map

    def parse(self) -> Tuple[List[List[int]], List[int], List[int], TerrainCosts, ProblemParameters]:
        """
        Parse the input file and return problem configuration.

        Returns:
            (terrain_map, harbours, stores, terrain_costs, params)
        """
        with open(self.filename, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        # Remove comments and empty lines
        lines = [line.strip() for line in lines if line.strip() and not line.strip().startswith('#')]

        terrain_map = []
        harbours = []
        stores = []
        path_costs = {}
        setup_costs = {}
        capacities = {}

        i = 0
        while i < len(lines):
            line = lines[i]

            if line.startswith('GRID_SIZE:'):
                # Parse grid dimensions (for validation)
                parts = line.split(':')[1].strip().split()
                rows, cols = int(parts[0]), int(parts[1])

            elif line.startswith('MAP_FILE:'):
                # Load terrain map from CSV file
                csv_file = line.split(':')[1].strip()
                # Handle relative paths
                if not os.path.isabs(csv_file):
                    csv_file = os.path.join(os.path.dirname(self.filename), csv_file)
                terrain_map = self.load_map_from_csv(csv_file)

            elif line.startswith('TERRAIN_MAP:'):
                # Parse terrain map
                i += 1
                while i < len(lines) and not any(lines[i].startswith(key) for key in ['HARBOURS:', 'STORES:', 'PATH_COSTS:', 'SETUP_COSTS:', 'CAPACITIES:', 'MIN_', 'MAX_', 'SHORTAGE_']):
                    row = [int(x) for x in lines[i].split()]
                    terrain_map.append(row)
                    i += 1
                i -= 1  # Back up one line

            elif line.startswith('HARBOURS:'):
                # Parse harbour supplies
                parts = line.split(':')[1].strip().split()
                harbours = [int(x) for x in parts]

            elif line.startswith('STORES:'):
                # Parse store demands
                parts = line.split(':')[1].strip().split()
                stores = [int(x) for x in parts]

            elif line.startswith('PATH_COSTS:'):
                # Parse path costs
                i += 1
                while i < len(lines) and ':' in lines[i] and not lines[i].isupper():
                    terrain_name, cost = lines[i].split(':')
                    terrain_name = terrain_name.strip()
                    cost = int(cost.strip())
                    if terrain_name in self.terrain_name_map:
                        path_costs[self.terrain_name_map[terrain_name]] = cost
                    i += 1
                i -= 1

            elif line.startswith('SETUP_COSTS:'):
                # Parse setup costs
                i += 1
                while i < len(lines) and ':' in lines[i] and not lines[i].isupper():
                    terrain_name, cost = lines[i].split(':')
                    terrain_name = terrain_name.strip()
                    cost = int(cost.strip())
                    if terrain_name in self.terrain_name_map:
                        setup_costs[self.terrain_name_map[terrain_name]] = cost
                    i += 1
                i -= 1

            elif line.startswith('CAPACITIES:'):
                # Parse capacities
                i += 1
                while i < len(lines) and ':' in lines[i] and not lines[i].isupper():
                    terrain_name, capacity = lines[i].split(':')
                    terrain_name = terrain_name.strip()
                    capacity = int(capacity.strip())
                    if terrain_name in self.terrain_name_map:
                        capacities[self.terrain_name_map[terrain_name]] = capacity
                    i += 1
                i -= 1

            elif line.startswith('MIN_FACILITIES:'):
                min_facilities = int(line.split(':')[1].strip())

            elif line.startswith('MAX_FACILITIES:'):
                max_facilities = int(line.split(':')[1].strip())

            elif line.startswith('MIN_DISTANCE_EDGES:'):
                min_distance_edges = int(line.split(':')[1].strip())

            elif line.startswith('SHORTAGE_PENALTY:'):
                shortage_penalty = float(line.split(':')[1].strip())

            i += 1

        # Create objects
        terrain_costs = TerrainCosts(
            path_costs=path_costs,
            setup_costs=setup_costs,
            capacities=capacities
        )

        params = ProblemParameters(
            min_facilities=min_facilities,
            max_facilities=max_facilities,
            min_distance_edges=min_distance_edges,
            shortage_penalty=shortage_penalty
        )

        return terrain_map, harbours, stores, terrain_costs, params

    @staticmethod
    def validate_input(terrain_map: List[List[int]], harbours: List[int], stores: List[int]) -> bool:
        """
        Validate that input data is consistent.

        Args:
            terrain_map: The terrain grid
            harbours: Port supplies
            stores: Store demands

        Returns:
            True if valid, raises ValueError otherwise
        """
        rows = len(terrain_map)
        cols = len(terrain_map[0])

        # Check harbour count (should be rows+1 for intersections: 0 to rows)
        if len(harbours) != rows + 1:
            raise ValueError(f"Number of harbours ({len(harbours)}) must equal number of intersection rows ({rows + 1})")

        # Check store count (should be rows+1 for intersections: 0 to rows)
        if len(stores) != rows + 1:
            raise ValueError(f"Number of stores ({len(stores)}) must equal number of intersection rows ({rows + 1})")

        # Check all rows have same length
        for i, row in enumerate(terrain_map):
            if len(row) != cols:
                raise ValueError(f"Row {i} has {len(row)} columns, expected {cols}")

        # Check terrain codes are valid (1-6)
        for i, row in enumerate(terrain_map):
            for j, terrain in enumerate(row):
                if terrain < 1 or terrain > 6:
                    raise ValueError(f"Invalid terrain code {terrain} at position ({i}, {j})")

        return True


def load_problem_from_file(filename: str) -> Tuple[List[List[int]], List[int], List[int], TerrainCosts, ProblemParameters]:
    """
    Load problem configuration from a text file.

    Args:
        filename: Path to input file

    Returns:
        (terrain_map, harbours, stores, terrain_costs, params)
    """
    parser = InputFileParser(filename)
    config = parser.parse()

    # Validate input
    InputFileParser.validate_input(config[0], config[1], config[2])

    return config


if __name__ == "__main__":
    # Test the parser
    print("Testing input file parser...\n")

    try:
        terrain_map, harbours, stores, terrain_costs, params = load_problem_from_file('problem_input.txt')

        print("✓ Successfully loaded problem from file!")
        print(f"\nMap size: {len(terrain_map)} × {len(terrain_map[0])}")
        print(f"Total supply: {sum(harbours)}")
        print(f"Total demand: {sum(stores)}")
        print(f"Min facilities: {params.min_facilities}")
        print(f"Max facilities: {params.max_facilities}")
        print(f"Min distance: {params.min_distance_edges} edges")
        print(f"Shortage penalty: {params.shortage_penalty}")

        print("\nFirst 3 rows of terrain map:")
        for i in range(min(3, len(terrain_map))):
            print(f"  Row {i}: {terrain_map[i]}")

        print("\nPath costs:")
        for terrain, cost in sorted(terrain_costs.path_costs.items(), key=lambda x: x[0].value):
            print(f"  {terrain.name}: {cost}")

    except Exception as e:
        print(f"✗ Error loading problem: {e}")
