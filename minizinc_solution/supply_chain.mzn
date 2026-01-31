% =====================================================================
% Supply Chain Network Optimization - MiniZinc Model
% =====================================================================
%
% Mathematical Programming Solution for Facility Location and Flow Routing
%
% DECISION VARIABLES:
%   - open[l]: Binary - Whether facility l is opened
%   - flow_port_to_loc[p,l]: Integer - Flow from port p to location l
%   - flow_loc_to_store[l,s]: Integer - Flow from location l to store s
%   - shortage[s]: Integer - Unmet demand at store s
%
% OBJECTIVE:
%   Minimize total cost = Setup cost + Transport cost + Shortage penalty
%
% CONSTRAINTS:
%   1. Number of facilities between min and max
%   2. Manhattan distance >= min_distance between facilities
%   3. Manhattan distance >= min_distance from facilities to ports
%   4. Manhattan distance >= min_distance from facilities to stores
%   5. Flow conservation at each location
%   6. Capacity constraints at each location
%   7. Supply constraints at each port
%   8. Demand satisfaction at each store (with shortages allowed)
% =====================================================================

% ===== PARAMETERS =====

% Grid dimensions
int: rows;
int: cols;

% Number of entities
int: n_ports;         % Number of ports (supply points)
int: n_stores;        % Number of stores (demand points)
int: n_locations;     % Number of valid intersection locations

% Facility constraints
int: min_facilities;  % Minimum number of facilities to open
int: max_facilities;  % Maximum number of facilities to open
int: min_distance;    % Minimum Manhattan distance (edges)

% Cost parameters
float: shortage_penalty;  % Penalty per unit of unmet demand

% Port supplies (amount available at each port)
array[1..n_ports] of int: port_supply;

% Store demands (amount required at each store)
array[1..n_stores] of int: store_demand;

% Setup cost for each location
array[1..n_locations] of int: setup_cost;

% Capacity for each location
array[1..n_locations] of int: capacity;

% Transport costs from Dijkstra (-1 means unreachable).
array[1..n_ports, 1..n_locations] of int: port_to_location_cost;
array[1..n_locations, 1..n_stores] of int: location_to_store_cost;

% Manhattan distances for constraint checking
array[1..n_locations, 1..n_locations] of int: manhattan_between_locations;
array[1..n_locations, 1..n_ports] of int: manhattan_location_to_port;
array[1..n_locations, 1..n_stores] of int: manhattan_location_to_store;

% Location coordinates (for output)
array[1..n_locations] of int: location_rows;
array[1..n_locations] of int: location_cols;


% ===== DECISION VARIABLES =====

% Binary: Whether to open a facility at location l
array[1..n_locations] of var 0..1: open;

% Flow from port p to location l
array[1..n_ports, 1..n_locations] of var 0..max(port_supply): flow_port_to_loc;

% Flow from location l to store s
array[1..n_locations, 1..n_stores] of var 0..max(store_demand): flow_loc_to_store;

% Shortage at each store (unmet demand)
array[1..n_stores] of var 0..max(store_demand): shortage;


% ===== CONSTRAINTS =====

% 1. Number of facilities must be within bounds
constraint sum(l in 1..n_locations)(open[l]) >= min_facilities;
constraint sum(l in 1..n_locations)(open[l]) <= max_facilities;

% 2. Manhattan distance between any two open facilities >= min_distance
constraint forall(l1 in 1..n_locations, l2 in l1+1..n_locations)(
    open[l1] + open[l2] <= 1 \/
    manhattan_between_locations[l1, l2] >= min_distance
);

% 3. Manhattan distance from each open facility to all ports >= min_distance
constraint forall(l in 1..n_locations, p in 1..n_ports)(
    open[l] = 0 \/
    manhattan_location_to_port[l, p] >= min_distance
);

% 4. Manhattan distance from each open facility to all stores >= min_distance
constraint forall(l in 1..n_locations, s in 1..n_stores)(
    open[l] = 0 \/
    manhattan_location_to_store[l, s] >= min_distance
);

% 5. Flow can only go to/from open facilities
constraint forall(p in 1..n_ports, l in 1..n_locations)(
    flow_port_to_loc[p, l] <= open[l] * port_supply[p] * bool2int(port_to_location_cost[p, l] >= 0)
);

constraint forall(l in 1..n_locations, s in 1..n_stores)(
    flow_loc_to_store[l, s] <= open[l] * store_demand[s] * bool2int(location_to_store_cost[l, s] >= 0)
);

% 6. Flow conservation at each location (inflow = outflow)
constraint forall(l in 1..n_locations)(
    sum(p in 1..n_ports)(flow_port_to_loc[p, l]) =
    sum(s in 1..n_stores)(flow_loc_to_store[l, s])
);

% 7. Capacity constraint at each location
constraint forall(l in 1..n_locations)(
    sum(p in 1..n_ports)(flow_port_to_loc[p, l]) <= open[l] * capacity[l]
);

% 8. Supply constraint at each port
constraint forall(p in 1..n_ports)(
    sum(l in 1..n_locations)(flow_port_to_loc[p, l]) <= port_supply[p]
);

% 9. Demand satisfaction at each store (with shortage)
constraint forall(s in 1..n_stores)(
    sum(l in 1..n_locations)(flow_loc_to_store[l, s]) + shortage[s] = store_demand[s]
);

% 10. Non-negativity constraints (implicitly defined by variable domains)


% ===== OBJECTIVE FUNCTION =====

% Setup cost: Sum of setup costs for open facilities
var int: total_setup_cost = sum(l in 1..n_locations)(open[l] * setup_cost[l]);

% Transport cost: Port to location + Location to store
var int: total_transport_cost =
    sum(p in 1..n_ports, l in 1..n_locations)(
        flow_port_to_loc[p, l] * port_to_location_cost[p, l]
    ) +
    sum(l in 1..n_locations, s in 1..n_stores)(
        flow_loc_to_store[l, s] * location_to_store_cost[l, s]
    );

% Shortage penalty cost
var float: total_shortage_cost = shortage_penalty * sum(s in 1..n_stores)(shortage[s]);

% Total cost to minimize
var float: total_cost = total_setup_cost + total_transport_cost + total_shortage_cost;

solve minimize total_cost;


% ===== OUTPUT =====

output [
    "===== SOLUTION =====\n",
    "Total Cost: ", show(total_cost), "\n",
    "  Setup Cost: ", show(total_setup_cost), "\n",
    "  Transport Cost: ", show(total_transport_cost), "\n",
    "  Shortage Cost: ", show(total_shortage_cost), "\n\n",

    "Number of Facilities: ", show(sum(l in 1..n_locations)(open[l])), "\n\n",

    "Facility Locations:\n",
    show([l | l in 1..n_locations where fix(open[l]) = 1]), "\n",
    "Coordinates:\n",
    show([(location_rows[l], location_cols[l]) | l in 1..n_locations where fix(open[l]) = 1]), "\n",
    "Capacities:\n",
    show([capacity[l] | l in 1..n_locations where fix(open[l]) = 1]), "\n",
    "Setup Costs:\n",
    show([setup_cost[l] | l in 1..n_locations where fix(open[l]) = 1]), "\n\n",

    "===== FLOW SUMMARY =====\n",
    "Port to Location Flows (non-zero):\n",
    show([(p, l, flow_port_to_loc[p,l]) | p in 1..n_ports, l in 1..n_locations where fix(flow_port_to_loc[p,l]) > 0]), "\n\n",

    "Location to Store Flows (non-zero):\n",
    show([(l, s, flow_loc_to_store[l,s]) | l in 1..n_locations, s in 1..n_stores where fix(flow_loc_to_store[l,s]) > 0]), "\n\n",

    "Store Shortages:\n",
    show([shortage[s] | s in 1..n_stores]), "\n",
    "======================================================================\n"
];
