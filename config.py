"""
Configuration file for custom problem instances.
Modify this file to solve different supply chain optimization problems.
"""

from supply_chain_optimizer import Terrain, TerrainCosts, ProblemParameters


def get_custom_configuration():
    """
    Define your custom problem configuration here.

    Returns:
        terrain_map, harbours, stores, terrain_costs, params
    """

    # ========== MAP CONFIGURATION ==========
    # Define your terrain map as a 2D list
    # Use terrain codes: 1=City, 2=Mountain, 3=Grassland, 4=Forest, 5=Desert, 6=Swamp

    terrain_map = [
        [4, 3, 4, 3, 2, 6, 6, 4, 3],
        [3, 3, 4, 5, 2, 6, 3, 4, 3],
        [4, 2, 3, 4, 3, 3, 4, 3, 6],
        [3, 3, 4, 5, 5, 6, 4, 2, 6],
        [2, 4, 5, 6, 2, 3, 3, 6, 6],
        [5, 4, 2, 5, 5, 6, 5, 2, 5],
        [2, 5, 5, 6, 5, 6, 5, 6, 4],
        [5, 3, 5, 5, 6, 4, 3, 5, 3]
    ]

    # ========== PORTS AND STORES ==========
    # Harbours: Supply quantities at ports on LEFT boundary (top to bottom)
    # Must have same length as number of rows
    harbours = [0, 70, 40, 0, 120, 80, 0, 0, 200]

    # Stores: Demand quantities at stores on RIGHT boundary (top to bottom)
    # Must have same length as number of rows
    stores = [0, 230, 70, 10, 0, 0, 100, 0, 100]

    # ========== TERRAIN COSTS ==========
    # Path costs: Cost added to path for each adjacent terrain type
    path_costs = {
        Terrain.CITY: 20,
        Terrain.MOUNTAIN: 60,
        Terrain.GRASSLAND: 40,
        Terrain.FOREST: 50,
        Terrain.DESERT: 90,
        Terrain.SWAMP: 110
    }

    # Setup costs: Cost to establish inventory adjacent to each terrain type
    setup_costs = {
        Terrain.CITY: 1200,
        Terrain.MOUNTAIN: 600,
        Terrain.GRASSLAND: 1000,
        Terrain.FOREST: 700,
        Terrain.DESERT: 500,
        Terrain.SWAMP: 300
    }

    # Capacities: Capacity contribution of each terrain type
    capacities = {
        Terrain.CITY: 15,
        Terrain.MOUNTAIN: 20,
        Terrain.GRASSLAND: 15,
        Terrain.FOREST: 10,
        Terrain.DESERT: 30,
        Terrain.SWAMP: 25
    }

    terrain_costs = TerrainCosts(
        path_costs=path_costs,
        setup_costs=setup_costs,
        capacities=capacities
    )

    # ========== PROBLEM PARAMETERS ==========
    params = ProblemParameters(
        min_facilities=2,      # Minimum number of inventory facilities
        max_facilities=6,      # Maximum number of inventory facilities
        min_distance_edges=3,  # Minimum distance (in edges) between facilities and from ports
        shortage_penalty=1000  # Penalty cost per unit of unmet demand
    )

    return terrain_map, harbours, stores, terrain_costs, params


# Quick test configurations for different scenarios
def get_small_test_problem():
    """Small 5x5 problem for quick testing"""
    terrain_map = [
        [1, 3, 4, 3, 5],
        [3, 2, 3, 4, 5],
        [4, 3, 5, 3, 6],
        [3, 4, 3, 5, 4],
        [5, 3, 4, 3, 2]
    ]

    harbours = [0, 50, 30, 40, 0]
    stores = [0, 60, 30, 0, 30]

    terrain_costs = TerrainCosts(
        path_costs={
            Terrain.CITY: 20, Terrain.MOUNTAIN: 60, Terrain.GRASSLAND: 40,
            Terrain.FOREST: 50, Terrain.DESERT: 90, Terrain.SWAMP: 110
        },
        setup_costs={
            Terrain.CITY: 1200, Terrain.MOUNTAIN: 600, Terrain.GRASSLAND: 1000,
            Terrain.FOREST: 700, Terrain.DESERT: 500, Terrain.SWAMP: 300
        },
        capacities={
            Terrain.CITY: 15, Terrain.MOUNTAIN: 20, Terrain.GRASSLAND: 15,
            Terrain.FOREST: 10, Terrain.DESERT: 30, Terrain.SWAMP: 25
        }
    )

    params = ProblemParameters(
        min_facilities=1,
        max_facilities=3,
        min_distance_edges=3,
        shortage_penalty=1000
    )

    return terrain_map, harbours, stores, terrain_costs, params


def get_large_test_problem():
    """Larger 12x15 problem for stress testing"""
    import random
    random.seed(42)

    # Generate random terrain
    terrain_map = [
        [random.randint(1, 6) for _ in range(15)]
        for _ in range(12)
    ]

    # Random supply and demand
    harbours = [random.randint(0, 100) if random.random() > 0.3 else 0 for _ in range(12)]
    stores = [random.randint(0, 100) if random.random() > 0.3 else 0 for _ in range(12)]

    terrain_costs = TerrainCosts(
        path_costs={
            Terrain.CITY: 20, Terrain.MOUNTAIN: 60, Terrain.GRASSLAND: 40,
            Terrain.FOREST: 50, Terrain.DESERT: 90, Terrain.SWAMP: 110
        },
        setup_costs={
            Terrain.CITY: 1200, Terrain.MOUNTAIN: 600, Terrain.GRASSLAND: 1000,
            Terrain.FOREST: 700, Terrain.DESERT: 500, Terrain.SWAMP: 300
        },
        capacities={
            Terrain.CITY: 15, Terrain.MOUNTAIN: 20, Terrain.GRASSLAND: 15,
            Terrain.FOREST: 10, Terrain.DESERT: 30, Terrain.SWAMP: 25
        }
    )

    params = ProblemParameters(
        min_facilities=3,
        max_facilities=10,
        min_distance_edges=3,
        shortage_penalty=1000
    )

    return terrain_map, harbours, stores, terrain_costs, params
