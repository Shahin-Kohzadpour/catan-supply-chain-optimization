"""
Supply Chain Network Optimization Project
==========================================
This module implements a heuristic solution for the supply chain optimization problem
in the country of CATAN. The solution uses a greedy construction heuristic combined
with local search optimization.

Author: Supply Chain Optimizer
Date: December 2025
"""

import heapq
import time
from typing import List, Tuple, Dict, Set
from dataclasses import dataclass
from enum import IntEnum


class Terrain(IntEnum):
    """Terrain types with their numeric codes"""
    CITY = 1
    MOUNTAIN = 2
    GRASSLAND = 3
    FOREST = 4
    DESERT = 5
    SWAMP = 6


@dataclass
class TerrainCosts:
    """Costs associated with each terrain type"""
    path_costs: Dict[Terrain, int]  # Cost added to adjacent paths
    setup_costs: Dict[Terrain, int]  # Cost to setup inventory adjacent to terrain
    capacities: Dict[Terrain, int]   # Capacity contribution of terrain


@dataclass
class ProblemParameters:
    """Parameters for the optimization problem"""
    min_facilities: int
    max_facilities: int
    min_distance_edges: int  # Minimum distance between facilities and from ports
    shortage_penalty: float


class SupplyChainOptimizer:
    """
    Main optimizer class that solves the supply chain network problem using
    a greedy heuristic with local search improvements.
    """

    def __init__(self, terrain_map: List[List[int]], harbours: List[int],
                 stores: List[int], terrain_costs: TerrainCosts,
                 params: ProblemParameters):
        """
        Initialize the optimizer with problem configuration.

        Args:
            terrain_map: N×M grid where each cell contains a Terrain code
            harbours: Supply quantities at each port (left boundary, top to bottom)
            stores: Demand quantities at each store (right boundary, top to bottom)
            terrain_costs: Costs associated with terrain types
            params: Problem parameters and constraints
        """
        self.map = terrain_map
        self.rows = len(terrain_map)
        self.cols = len(terrain_map[0])
        self.harbours = harbours
        self.stores = stores
        self.terrain_costs = terrain_costs
        self.params = params

        # Graph representation: nodes are grid intersections
        # An intersection at (r, c) is between grid cells
        self.intersection_rows = self.rows + 1
        self.intersection_cols = self.cols + 1

        # Port and store positions (as intersection coordinates)
        self.port_positions = [(i, 0) for i in range(len(harbours))]
        self.store_positions = [(i, self.cols) for i in range(len(stores))]

        # Solution state
        self.selected_inventories: Set[Tuple[int, int]] = set()
        self.best_solution = None
        self.best_cost = float('inf')

        # Logging
        self.log_messages = []
        self._distance_cache = {}




        self.terrain_map = terrain_map


    def log(self, message: str):
        """Add a message to the solution log"""
        self.log_messages.append(message)
        print(message)

    def is_valid_intersection(self, r: int, c: int) -> bool:
        """
        Check if an intersection point has exactly 4 adjacent regions,
        and that not all 4 adjacent terrains are the same type.

        Args:
            r, c: Intersection coordinates

        Returns:
            True if the intersection has 4 adjacent grid cells and
            they are not all the same terrain type
        """
        # Intersection (r, c) is surrounded by cells:
        # Top-left: (r-1, c-1), Top-right: (r-1, c)
        # Bottom-left: (r, c-1), Bottom-right: (r, c)

        if r <= 0 or r >= self.rows or c <= 0 or c >= self.cols:
            return False

        # Get the 4 adjacent terrain types
        terrain_top_left = Terrain(self.map[r-1][c-1])
        terrain_top_right = Terrain(self.map[r-1][c])
        terrain_bottom_left = Terrain(self.map[r][c-1])
        terrain_bottom_right = Terrain(self.map[r][c])

        # Check if all 4 terrains are the same type
        if (terrain_top_left == terrain_top_right ==
            terrain_bottom_left == terrain_bottom_right):
            return False

        return True


    def get_adjacent_terrains(self, r: int, c: int) -> List[Terrain]:
        """
        Get the 4 terrain types adjacent to an intersection.

        Args:
            r, c: Intersection coordinates

        Returns:
            List of 4 Terrain types (top-left, top-right, bottom-left, bottom-right)
        """
        terrains = [
            Terrain(self.map[r-1][c-1]),  # Top-left
            Terrain(self.map[r-1][c]),    # Top-right
            Terrain(self.map[r][c-1]),    # Bottom-left
            Terrain(self.map[r][c])       # Bottom-right
        ]
        return terrains

    def calculate_inventory_cost(self, r: int, c: int) -> int:
        """Calculate the setup cost for an inventory at intersection (r, c)"""
        terrains = self.get_adjacent_terrains(r, c)
        cost = sum(self.terrain_costs.setup_costs[t] for t in terrains)
        return cost

    def calculate_inventory_capacity(self, r: int, c: int) -> int:
        """Calculate the capacity of an inventory at intersection (r, c)"""
        terrains = self.get_adjacent_terrains(r, c)
        capacity = sum(self.terrain_costs.capacities[t] for t in terrains)
        return capacity

    def can_traverse_path(self, r1: int, c1: int, r2: int, c2: int):
        """
        Returns (is_valid, cost).
        A valid path must lie between exactly two regions.
        """

        # Must be adjacent intersections
        if abs(r1 - r2) + abs(c1 - c2) != 1:
            return False, float('inf')

        # Horizontal edge
        if r1 == r2:
            r = r1
            c = min(c1, c2)

            # Adjacent regions: above and below
            if r == 0 or r == self.rows:
                return False, float('inf')

            cell1 = (r - 1, c)
            cell2 = (r, c)

        # Vertical edge
        else:
            r = min(r1, r2)
            c = c1

            # Adjacent regions: left and right
            if c == 0 or c == self.cols:
                return False, float('inf')

            cell1 = (r, c - 1)
            cell2 = (r, c)

        terrain1 = Terrain(self.map[cell1[0]][cell1[1]])
        terrain2 = Terrain(self.map[cell2[0]][cell2[1]])

        # Prohibited: same terrain
        if terrain1 == terrain2:
            return False, float('inf')

        cost = (
            self.terrain_costs.path_costs[terrain1]
            + self.terrain_costs.path_costs[terrain2]
        )

        return True, cost


    def get_neighbors(self, r: int, c: int) -> List[Tuple[int, int, int]]:
        """
        Get valid neighboring intersections with path costs.

        Returns:
            List of (neighbor_r, neighbor_c, cost) tuples
        """
        neighbors = []
        for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nr, nc = r + dr, c + dc
            if 0 <= nr <= self.rows and 0 <= nc <= self.cols:
                valid, cost = self.can_traverse_path(r, c, nr, nc)
                if valid:
                    neighbors.append((nr, nc, cost))
        return neighbors

    def dijkstra(self, start_r: int, start_c: int) -> Dict[Tuple[int, int], Tuple[float, int]]:
        """
        Compute shortest paths from a source intersection using Dijkstra's algorithm.

        Args:
            start_r, start_c: Source intersection coordinates

        Returns:
            Dictionary mapping (r, c) to (distance, edge_count)
        """
        source = (start_r, start_c)
        if source in self._distance_cache:
            return self._distance_cache[source]

        dist = {source: (0, 0)}
        pq = [(0, 0, start_r, start_c)]  # (cost, edge_count, r, c)

        while pq:
            cost, edges, r, c = heapq.heappop(pq)

            if (r, c) in dist and dist[(r, c)][0] < cost:
                continue

            for nr, nc, path_cost in self.get_neighbors(r, c):
                new_cost = cost + path_cost
                new_edges = edges + 1

                if (nr, nc) not in dist or new_cost < dist[(nr, nc)][0]:
                    dist[(nr, nc)] = (new_cost, new_edges)
                    heapq.heappush(pq, (new_cost, new_edges, nr, nc))

        self._distance_cache[source] = dist
        return dist

    def get_valid_inventory_locations(self) -> List[Tuple[int, int]]:
        """
        Get all valid inventory locations (intersections with 4 neighbors).
        Also filters by min_distance_edges constraint from ports and stores.

        Returns:
            List of (r, c) coordinates for valid inventory locations
        """
        valid_locations = []
        min_dist = self.params.min_distance_edges

        for r in range(1, self.rows):
            for c in range(1, self.cols):
                if not self.is_valid_intersection(r, c):
                    continue

                # Check minimum Manhattan distance from all ports
                valid_from_ports = True
                for port_pos in self.port_positions:
                    manhattan_dist = abs(r - port_pos[0]) + abs(c - port_pos[1])
                    if manhattan_dist < min_dist:
                        valid_from_ports = False
                        break

                if not valid_from_ports:
                    continue

                # Check minimum Manhattan distance from all stores
                valid_from_stores = True
                for store_pos in self.store_positions:
                    manhattan_dist = abs(r - store_pos[0]) + abs(c - store_pos[1])
                    if manhattan_dist < min_dist:
                        valid_from_stores = False
                        break

                if valid_from_stores:
                    valid_locations.append((r, c))

        return valid_locations

    def check_distance_constraint(self, loc: Tuple[int, int],
                                  existing_locs: Set[Tuple[int, int]]) -> bool:
        """
        Check if a location satisfies minimum Manhattan distance constraint from existing facilities, ports, and stores.

        Args:
            loc: Location to check
            existing_locs: Set of already selected inventory locations

        Returns:
            True if distance constraints are satisfied
        """
        min_dist = self.params.min_distance_edges

        # Check Manhattan distance from ports
        for port_pos in self.port_positions:
            manhattan_dist = abs(loc[0] - port_pos[0]) + abs(loc[1] - port_pos[1])
            if manhattan_dist < min_dist:
                return False

        # Check Manhattan distance from stores
        for store_pos in self.store_positions:
            manhattan_dist = abs(loc[0] - store_pos[0]) + abs(loc[1] - store_pos[1])
            if manhattan_dist < min_dist:
                return False

        # Check Manhattan distance from existing inventories
        for existing_loc in existing_locs:
            manhattan_dist = abs(loc[0] - existing_loc[0]) + abs(loc[1] - existing_loc[1])
            if manhattan_dist < min_dist:
                return False

        return True

    def calculate_total_cost(self, inventory_locations: Set[Tuple[int, int]]) -> Tuple[float, Dict]:
        """
        Calculate the total cost for a given set of inventory locations.

        Args:
            inventory_locations: Set of (r, c) inventory positions

        Returns:
            (total_cost, details): Total cost and breakdown details
        """
        if not inventory_locations:
            # No inventories - all demands incur shortage penalty
            shortage_cost = sum(self.stores) * self.params.shortage_penalty
            return shortage_cost, {
                'setup_cost': 0,
                'transport_cost': 0,
                'shortage_cost': shortage_cost,
                'total_satisfied': 0
            }

        # Calculate setup costs
        setup_cost = sum(self.calculate_inventory_cost(r, c)
                        for r, c in inventory_locations)

        # Calculate capacities
        inventory_capacities = {
            loc: self.calculate_inventory_capacity(loc[0], loc[1])
            for loc in inventory_locations
        }

        # Calculate shortest paths from all ports to all inventories
        port_to_inventory_costs = {}
        for i, port_pos in enumerate(self.port_positions):
            if self.harbours[i] > 0:
                distances = self.dijkstra(port_pos[0], port_pos[1])
                port_to_inventory_costs[i] = {
                    loc: distances.get(loc, (float('inf'), 0))[0]
                    for loc in inventory_locations
                }

        # Calculate shortest paths from all inventories to all stores
        inventory_to_store_costs = {}
        for loc in inventory_locations:
            distances = self.dijkstra(loc[0], loc[1])
            inventory_to_store_costs[loc] = {
                i: distances.get(self.store_positions[i], (float('inf'), 0))[0]
                for i in range(len(self.stores))
            }

        # Greedy flow assignment
        transport_cost = 0
        total_satisfied = 0
        port_supplies = list(self.harbours)
        inventory_available = {loc: cap for loc, cap in inventory_capacities.items()}
        store_demands = list(self.stores)

        # Track flows for detailed logging
        port_to_inventory_flows = {i: {} for i in range(len(self.harbours))}  # port_idx -> {inv_loc: amount}
        inventory_to_store_flows = {loc: {} for loc in inventory_locations}  # inv_loc -> {store_idx: amount}

        # Phase 1: Route from ports to inventories (choose cheapest routes)
        inventory_stock = {loc: 0 for loc in inventory_locations}

        for port_idx in range(len(self.harbours)):
            if port_supplies[port_idx] <= 0:
                continue

            # Sort inventories by cost for this port
            sorted_inventories = sorted(
                inventory_locations,
                key=lambda loc: port_to_inventory_costs.get(port_idx, {}).get(loc, float('inf'))
            )

            for inv_loc in sorted_inventories:
                if port_supplies[port_idx] <= 0:
                    break

                cost = port_to_inventory_costs.get(port_idx, {}).get(inv_loc, float('inf'))
                if cost == float('inf'):
                    continue

                # Ship as much as possible
                available_capacity = inventory_available[inv_loc]
                amount = min(port_supplies[port_idx], available_capacity)

                if amount > 0:
                    transport_cost += cost * amount
                    port_supplies[port_idx] -= amount
                    inventory_available[inv_loc] -= amount
                    inventory_stock[inv_loc] += amount

                    # Track flow
                    port_to_inventory_flows[port_idx][inv_loc] = amount    # Possible problem !!!!!!!!!!

        # Phase 2: Route from inventories to stores (choose cheapest routes)
        for store_idx in range(len(self.stores)):
            if store_demands[store_idx] <= 0:
                continue

            # Sort inventories by cost to this store
            sorted_inventories = sorted(
                inventory_locations,
                key=lambda loc: inventory_to_store_costs.get(loc, {}).get(store_idx, float('inf'))
            )

            for inv_loc in sorted_inventories:
                if store_demands[store_idx] <= 0:
                    break

                cost = inventory_to_store_costs.get(inv_loc, {}).get(store_idx, float('inf'))
                if cost == float('inf'):
                    continue

                # Ship as much as possible
                available_stock = inventory_stock[inv_loc]
                amount = min(store_demands[store_idx], available_stock)

                if amount > 0:
                    transport_cost += cost * amount
                    store_demands[store_idx] -= amount
                    inventory_stock[inv_loc] -= amount
                    total_satisfied += amount

                    # Track flow
                    if store_idx not in inventory_to_store_flows[inv_loc]:
                        inventory_to_store_flows[inv_loc][store_idx] = 0
                    inventory_to_store_flows[inv_loc][store_idx] += amount

        # Calculate shortage penalty
        total_shortage = sum(store_demands)
        shortage_cost = total_shortage * self.params.shortage_penalty

        total_cost = setup_cost + transport_cost + shortage_cost

        details = {
            'setup_cost': setup_cost,
            'transport_cost': transport_cost,
            'shortage_cost': shortage_cost,
            'total_satisfied': total_satisfied,
            'total_demand': sum(self.stores),
            'total_shortage': total_shortage,
            'port_to_inventory_flows': port_to_inventory_flows,
            'inventory_to_store_flows': inventory_to_store_flows
        }

        return total_cost, details

    def greedy_construction(self) -> Set[Tuple[int, int]]:
        """
        Construct an initial solution using a greedy heuristic with a gravity/attraction-based score.

        Gravity score for a candidate facility location l:
            score_gravity(l) = capacity(l) * A_S(l) * A_P(l) / c_setup(l)

        where:
            A_S(l) = sum( demand[s] / (d_ls[s][l] + eps) for s in stores )
            A_P(l) = sum( supply[p] / (d_pl[p][l] + eps) for p in ports )

        Distances:
        - d_ls[s][l] is the (precomputed) shortest-path distance between store s (at store_positions[s])
            and location l.
        - d_pl[p][l] is the (precomputed) shortest-path distance between port p (at port_positions[p])
            and location l.

        This method computes these distances on-the-fly (once per store/port) using Dijkstra,
        then computes A_S and A_P for each candidate, and finally sorts/chooses greedily
        subject to distance constraints and max/min facility limits.
        """
        self.log("\n=== GREEDY CONSTRUCTION PHASE (GRAVITY SCORE) ===")

        valid_locations = self.get_valid_inventory_locations()
        self.log(f"Found {len(valid_locations)} valid intersection locations")

        # -----------------------------
        # Small epsilon to avoid division by zero
        # (feel free to expose this in ProblemParameters if you want)
        # -----------------------------
        eps: float = 1e-9

        # -----------------------------
        # 1) Precompute shortest-path distances needed for A_S and A_P
        #    - store_dist[s_idx][loc] = shortest path cost from store s to loc
        #    - port_dist[p_idx][loc]  = shortest path cost from port p to loc
        #
        # Since the graph edges/costs are undirected in this model, store->loc is
        # the same as loc->store, so we can run Dijkstra from the store node once.
        # -----------------------------
        store_dist: Dict[int, Dict[Tuple[int, int], float]] = {}
        port_dist: Dict[int, Dict[Tuple[int, int], float]] = {}

        # Only compute/store distances for stores/ports that actually matter (positive demand/supply)
        active_store_indices = [i for i, d in enumerate(self.stores) if d > 0]
        active_port_indices = [i for i, s in enumerate(self.harbours) if s > 0]

        self.log(f"Active stores (demand>0): {len(active_store_indices)}")
        self.log(f"Active ports  (supply>0): {len(active_port_indices)}")

        # Dijkstra from each active store to all intersections, but keep only distances to valid_locations
        for s_idx in active_store_indices:
            sr, sc = self.store_positions[s_idx]
            dist_map = self.dijkstra(sr, sc)  # (r,c) -> (distance_cost, edge_count)
            # Keep only the cost component for candidate locs
            store_dist[s_idx] = {loc: dist_map.get(loc, (float("inf"), 0))[0] for loc in valid_locations}

        # Dijkstra from each active port to all intersections, keep only distances to valid_locations
        for p_idx in active_port_indices:
            pr, pc = self.port_positions[p_idx]
            dist_map = self.dijkstra(pr, pc)
            port_dist[p_idx] = {loc: dist_map.get(loc, (float("inf"), 0))[0] for loc in valid_locations}

        # -----------------------------
        # 2) Compute attraction terms A_S(l) and A_P(l) for each candidate location
        # -----------------------------
        A_S: Dict[Tuple[int, int], float] = {loc: 0.0 for loc in valid_locations}
        A_P: Dict[Tuple[int, int], float] = {loc: 0.0 for loc in valid_locations}

        for loc in valid_locations:
            # Attraction to stores
            a_s = 0.0
            for s_idx in active_store_indices:
                d = store_dist[s_idx].get(loc, float("inf"))
                # If unreachable, contribute 0 (skip)
                if d == float("inf"):
                    continue
                a_s += float(self.stores[s_idx]) / (float(d) + eps)

            # Attraction to ports
            a_p = 0.0
            for p_idx in active_port_indices:
                d = port_dist[p_idx].get(loc, float("inf"))
                if d == float("inf"):
                    continue
                a_p += float(self.harbours[p_idx]) / (float(d) + eps)

            A_S[loc] = a_s
            A_P[loc] = a_p

        # -----------------------------
        # 3) Compute gravity score for each location and sort descending
        # -----------------------------
        location_scores = []
        for loc in valid_locations:
            setup_cost = self.calculate_inventory_cost(loc[0], loc[1])
            capacity = self.calculate_inventory_capacity(loc[0], loc[1])

            a_s = A_S[loc]
            a_p = A_P[loc]

            # If setup cost is 0 or negative (shouldn't happen with your cost model),
            # treat as extremely attractive to avoid division errors.
            if setup_cost <= 0:
                score = float("inf")
            else:
                score = (float(capacity) * a_s * a_p) / float(setup_cost)

            location_scores.append((loc, score, setup_cost, capacity, a_s, a_p))

        # Sort by gravity score (descending)
        location_scores.sort(key=lambda x: x[1], reverse=True)

        # -----------------------------
        # 4) Greedy selection using the new score
        # -----------------------------
        selected: Set[Tuple[int, int]] = set()

        for loc, score, setup, capacity, a_s, a_p in location_scores:
            if len(selected) >= self.params.max_facilities:
                break

            # Check distance constraints vs. ports/stores/other facilities
            if self.check_distance_constraint(loc, selected):
                selected.add(loc)
                self.log(
                    f"  Selected inventory at {loc}: "
                    f"setup_cost={setup}, capacity={capacity}, "
                    f"A_S={a_s:.4f}, A_P={a_p:.4f}, score_gravity={score:.6g}"
                )

                if len(selected) >= self.params.min_facilities:
                    cost, _details = self.calculate_total_cost(selected)
                    self.log(f"  Current cost with {len(selected)} facilities: {cost:.2f}")

        if len(selected) < self.params.min_facilities:
            self.log(
                f"WARNING: Could only select {len(selected)} facilities "
                f"(minimum required: {self.params.min_facilities})"
            )

        self.log(f"\nGreedy construction selected {len(selected)} facilities")
        return selected


    def local_search(self, initial_solution: Set[Tuple[int, int]],
                        max_iterations: int = 100,
                        iteration_callback=None) -> Set[Tuple[int, int]]:
            """
            Improve solution using local search.

            Args:
                initial_solution: Starting solution
                max_iterations: Maximum number of iterations
                iteration_callback: Optional callback function called after each iteration
                                with (iteration, current_solution, current_cost, description)

            Returns:
                Improved solution
            """
            self.log("\n=== LOCAL SEARCH OPTIMIZATION ===")

            current_solution = initial_solution.copy()
            current_cost, current_details = self.calculate_total_cost(current_solution)

            self.log(f"Initial cost: {current_cost:.2f}")
            self.log(f"  Setup: {current_details['setup_cost']:.2f}, "
                    f"Transport: {current_details['transport_cost']:.2f}, "
                    f"Shortage: {current_details['shortage_cost']:.2f}")

            # Call callback for initial state
            if iteration_callback:
                iteration_callback(0, current_solution.copy(), current_cost,
                                "Initial Solution (After Greedy Construction)")

            valid_locations = self.get_valid_inventory_locations()
            available_locations = [loc for loc in valid_locations if loc not in current_solution]

            best_solution = current_solution.copy()
            best_cost = current_cost

            improvements = 0

            for iteration in range(max_iterations):
                improved = False

                # --- PHASE 1: Try removing a facility (if above minimum) ---
                if len(current_solution) > self.params.min_facilities:
                    for loc in list(current_solution):
                        test_solution = current_solution - {loc}

                        # BUG FIX: Removed the unnecessary re-validation check here.
                        # The remaining set *must* be valid if the original set was valid.

                        test_cost, _ = self.calculate_total_cost(test_solution)

                        if test_cost < current_cost:
                            current_solution = test_solution
                            current_cost = test_cost
                            available_locations.append(loc)
                            improved = True
                            improvements += 1
                            self.log(f"  Iteration {iteration}: Removed {loc}, cost={test_cost:.2f}")

                            # Call callback after improvement
                            if iteration_callback:
                                iteration_callback(iteration + 1, current_solution.copy(),
                                                current_cost, f"Removed {loc}")
                            break  # First improvement strategy for removal

                if improved:
                    continue

                # --- PHASE 2: Try adding a facility (if below maximum) ---
                if len(current_solution) < self.params.max_facilities:
                    best_add = None
                    best_add_cost = current_cost

                    for loc in available_locations:
                        # CONSTRAINT CHECK IS CRITICAL HERE: Ensure new location respects others
                        if self.check_distance_constraint(loc, current_solution):
                            test_solution = current_solution | {loc}
                            test_cost, _ = self.calculate_total_cost(test_solution)

                            if test_cost < best_add_cost:
                                best_add = loc
                                best_add_cost = test_cost

                    if best_add is not None:
                        current_solution.add(best_add)
                        current_cost = best_add_cost
                        available_locations.remove(best_add)
                        improved = True
                        improvements += 1
                        self.log(f"  Iteration {iteration}: Added {best_add}, cost={best_add_cost:.2f}")

                        # Call callback after improvement
                        if iteration_callback:
                            iteration_callback(iteration + 1, current_solution.copy(),
                                            current_cost, f"Added {best_add}")

                if improved:
                    continue

                # --- PHASE 3: Try swapping facilities ---
                best_swap = None
                best_swap_cost = current_cost

                for remove_loc in list(current_solution):
                    temp_solution = current_solution - {remove_loc}

                    for add_loc in available_locations:
                        # CONSTRAINT CHECK IS CRITICAL HERE: Ensure new location respects the *rest* of the set
                        if self.check_distance_constraint(add_loc, temp_solution):
                            test_solution = temp_solution | {add_loc}
                            test_cost, _ = self.calculate_total_cost(test_solution)

                            if test_cost < best_swap_cost:
                                best_swap = (remove_loc, add_loc)
                                best_swap_cost = test_cost

                if best_swap is not None:
                    remove_loc, add_loc = best_swap
                    current_solution.remove(remove_loc)
                    current_solution.add(add_loc)
                    current_cost = best_swap_cost
                    available_locations.remove(add_loc)
                    available_locations.append(remove_loc)
                    improved = True
                    improvements += 1
                    self.log(f"  Iteration {iteration}: Swapped {remove_loc} -> {add_loc}, "
                            f"cost={best_swap_cost:.2f}")

                    # Call callback after improvement
                    if iteration_callback:
                        iteration_callback(iteration + 1, current_solution.copy(),
                                        current_cost, f"Swapped {remove_loc} -> {add_loc}")

                # Update best solution (in case the last accepted move wasn't the overall best, e.g., in Phase 2 or 3 best-improvement)
                if current_cost < best_cost:
                    best_solution = current_solution.copy()
                    best_cost = current_cost

                # If no improvement, terminate
                if not improved:
                    self.log(f"  No improvement found at iteration {iteration}, stopping.")
                    break

            self.log(f"\nLocal search completed with {improvements} improvements")

            return best_solution


    def solve(self, use_local_search: bool = True, iteration_callback=None) -> Dict:
        """
        Solve the supply chain optimization problem.

        Args:
            use_local_search: Whether to apply local search after greedy construction
            iteration_callback: Optional callback for visualization during local search

        Returns:
            Dictionary with solution details
        """
        self.log("="*70)
        self.log("SUPPLY CHAIN NETWORK OPTIMIZATION")
        self.log("="*70)
        self.log(f"\nProblem Configuration:")
        self.log(f"  Map size: {self.rows} × {self.cols}")
        self.log(f"  Ports: {len(self.harbours)} (total supply: {sum(self.harbours)})")
        self.log(f"  Stores: {len(self.stores)} (total demand: {sum(self.stores)})")
        self.log(f"  Facility constraints: min={self.params.min_facilities}, "
                f"max={self.params.max_facilities}")
        self.log(f"  Minimum distance: {self.params.min_distance_edges} edges (from ports, stores, and other facilities)")
        self.log(f"  Shortage penalty: {self.params.shortage_penalty}")

        start_time = time.time()

        self._distance_cache.clear()
        # Greedy construction
        solution = self.greedy_construction()

        # Local search optimization
        if use_local_search and solution:
            solution = self.local_search(solution, iteration_callback=iteration_callback)

        # Calculate final cost
        final_cost, details = self.calculate_total_cost(solution)

        elapsed_time = time.time() - start_time

        self.log("\n" + "="*70)
        self.log("FINAL SOLUTION")
        self.log("="*70)
        self.log(f"\nNumber of facilities: {len(solution)}")
        self.log(f"\nFacility Details:")

        for loc in sorted(solution):
            setup = self.calculate_inventory_cost(loc[0], loc[1])
            capacity = self.calculate_inventory_capacity(loc[0], loc[1])
            terrains = self.get_adjacent_terrains(loc[0], loc[1])
            self.log(f"  Location {loc}:")
            self.log(f"    Setup cost: {setup}")
            self.log(f"    Capacity: {capacity}")
            self.log(f"    Adjacent terrains: {[t.name for t in terrains]}")

        self.log(f"\nCost Breakdown:")
        self.log(f"  Setup cost:     {details['setup_cost']:>12.2f}")
        self.log(f"  Transport cost: {details['transport_cost']:>12.2f}")
        self.log(f"  Shortage cost:  {details['shortage_cost']:>12.2f}")
        self.log(f"  " + "-"*30)
        self.log(f"  TOTAL COST:     {final_cost:>12.2f}")

        self.log(f"\nPerformance Metrics:")
        self.log(f"  Demand satisfied: {details['total_satisfied']}/{details['total_demand']} "
                f"({100*details['total_satisfied']/details['total_demand']:.1f}%)")
        self.log(f"  Computation time: {elapsed_time:.3f} seconds")

        # Log detailed flow information
        self.log("\n" + "="*70)
        self.log("DETAILED FLOW ANALYSIS")
        self.log("="*70)

        # Port to Inventory flows
        self.log("\n--- FLOWS FROM PORTS TO INVENTORIES ---")
        port_to_inv = details['port_to_inventory_flows']
        for port_idx in range(len(self.harbours)):
            if port_idx in port_to_inv and port_to_inv[port_idx]:
                port_pos = self.port_positions[port_idx]
                self.log(f"\nPort {port_idx} at {port_pos} (Supply: {self.harbours[port_idx]}):")
                total_shipped = 0
                for inv_loc, amount in sorted(port_to_inv[port_idx].items()):
                    self.log(f"  -> Inventory {inv_loc}: {amount} units")
                    total_shipped += amount
                self.log(f"  Total shipped: {total_shipped} units")

        # Inventory to Store flows
        self.log("\n--- FLOWS FROM INVENTORIES TO STORES ---")
        inv_to_store = details['inventory_to_store_flows']
        for inv_loc in sorted(solution):
            if inv_loc in inv_to_store and inv_to_store[inv_loc]:
                capacity = self.calculate_inventory_capacity(inv_loc[0], inv_loc[1])
                self.log(f"\nInventory {inv_loc} (Capacity: {capacity}):")

                # Calculate total received from ports
                total_received = sum(
                    amount for port_flows in port_to_inv.values()
                    for loc, amount in port_flows.items() if loc == inv_loc
                )
                self.log(f"  Received from ports: {total_received} units")

                total_shipped = 0
                for store_idx, amount in sorted(inv_to_store[inv_loc].items()):
                    store_pos = self.store_positions[store_idx]
                    self.log(f"  -> Store {store_idx} at {store_pos} (Demand: {self.stores[store_idx]}): {amount} units")
                    total_shipped += amount
                self.log(f"  Total shipped to stores: {total_shipped} units")

        # Store demand satisfaction
        self.log("\n--- STORE DEMAND SATISFACTION ---")
        for store_idx in range(len(self.stores)):
            demand = self.stores[store_idx]
            if demand > 0:
                store_pos = self.store_positions[store_idx]
                total_received = sum(
                    amount for inv_flows in inv_to_store.values()
                    for idx, amount in inv_flows.items() if idx == store_idx
                )
                shortage = demand - total_received
                satisfaction = (total_received / demand * 100) if demand > 0 else 0
                status = "[OK]" if shortage == 0 else "[X]"
                self.log(f"{status} Store {store_idx} at {store_pos}: {total_received}/{demand} units ({satisfaction:.1f}% satisfied, shortage: {shortage})")

        self.log("\n" + "="*70)


        result = {
            'solution': solution,
            'cost': final_cost,
            'details': details,
            'computation_time': elapsed_time,
            'log': self.log_messages
        }

        return result


def create_example_problem():
    """Create the example problem from the project document"""

    # Example map (8x9 grid from the image)
    # 1=City, 2=Mountain, 3=Grassland, 4=Forest, 5=Desert, 6=Swamp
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

    # Harbours (supply at each port)
    harbours = [0, 70, 40, 0, 120, 80, 0, 0, 200]

    # Stores (demand at each store)
    stores = [0, 230, 70, 10, 0, 0, 100, 0, 100]

    # Terrain costs
    terrain_costs = TerrainCosts(
        path_costs={
            Terrain.CITY: 20,
            Terrain.MOUNTAIN: 60,
            Terrain.GRASSLAND: 40,
            Terrain.FOREST: 50,
            Terrain.DESERT: 90,
            Terrain.SWAMP: 110
        },
        setup_costs={
            Terrain.CITY: 1200,
            Terrain.MOUNTAIN: 600,
            Terrain.GRASSLAND: 1000,
            Terrain.FOREST: 700,
            Terrain.DESERT: 500,
            Terrain.SWAMP: 300
        },
        capacities={
            Terrain.CITY: 15,
            Terrain.MOUNTAIN: 20,
            Terrain.GRASSLAND: 15,
            Terrain.FOREST: 10,
            Terrain.DESERT: 30,
            Terrain.SWAMP: 25
        }
    )

    # Problem parameters
    params = ProblemParameters(
        min_facilities=2,
        max_facilities=6,
        min_distance_edges=3,
        shortage_penalty=1000
    )

    return terrain_map, harbours, stores, terrain_costs, params


if __name__ == "__main__":
    # Create and solve the example problem
    terrain_map, harbours, stores, terrain_costs, params = create_example_problem()

    optimizer = SupplyChainOptimizer(
        terrain_map=terrain_map,
        harbours=harbours,
        stores=stores,
        terrain_costs=terrain_costs,
        params=params
    )

    result = optimizer.solve(use_local_search=True)

    # Save log to file
    with open('solution_log.txt', 'w') as f:
        f.write('\n'.join(result['log']))

    print("\nSolution log saved to solution_log.txt")
