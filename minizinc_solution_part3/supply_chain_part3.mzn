%=============================================================================%
% Supply Chain Optimization - Part 3: Assignment-Based Model
%=============================================================================%
%
% MODEL DESCRIPTION:
% This model implements supply chain optimization with binary assignment
% constraints where each port must send all goods to exactly ONE facility,
% and each store must receive all goods from exactly ONE facility.
%
% KEY FEATURES:
% - Binary assignment variables (no splitting)
% - Infinite facility capacity
% - Flow conservation at facilities
% - Per-store shortage tracking
% - Distance constraints (Manhattan ≥ 3)
%
%=============================================================================%

% Problem dimensions
int: n_locations;          % Number of valid intersection locations
int: n_ports;              % Number of ports (suppliers)
int: n_stores;             % Number of stores (customers)
int: min_facilities;       % Minimum number of facilities to open
int: max_facilities;       % Maximum number of facilities to open
int: min_distance;         % Minimum Manhattan distance constraint

% Supply and demand
array[1..n_ports] of int: port_supply;      % Supply at each port
array[1..n_stores] of int: store_demand;    % Demand at each store

% Costs
array[1..n_locations] of int: setup_cost;   % Setup cost for each location
float: shortage_penalty;                     % Penalty per unit shortage

% Shortest-path costs from Dijkstra (-1 means unreachable).
array[1..n_ports, 1..n_locations] of int: port_to_location_cost;
array[1..n_locations, 1..n_stores] of int: location_to_store_cost;

% Manhattan distances for constraints
array[1..n_locations, 1..n_locations] of int: location_manhattan;
array[1..n_ports, 1..n_locations] of int: port_to_location_manhattan;
array[1..n_locations, 1..n_stores] of int: location_to_store_manhattan;

%=============================================================================%
% DECISION VARIABLES
%=============================================================================%

% Facility decisions
array[1..n_locations] of var 0..1: facility_open;  % 1 if facility is opened

% Binary assignment variables
array[1..n_ports, 1..n_locations] of var 0..1: port_assigned;    % port p → facility i
array[1..n_stores, 1..n_locations] of var 0..1: store_assigned;  % store s ← facility i

% Shortage variables (per store)
array[1..n_stores] of var 0..max(store_demand): shortage;

%=============================================================================%
% CONSTRAINTS
%=============================================================================%

% 1. FACILITY COUNT CONSTRAINTS
constraint sum(i in 1..n_locations)(facility_open[i]) >= min_facilities;
constraint sum(i in 1..n_locations)(facility_open[i]) <= max_facilities;

% 2. BINARY ASSIGNMENT CONSTRAINTS

% Each port assigned to exactly one facility
constraint forall(p in 1..n_ports)(
    sum(i in 1..n_locations)(port_assigned[p,i]) = 1
);

% Each store assigned to exactly one facility
constraint forall(s in 1..n_stores)(
    sum(i in 1..n_locations)(store_assigned[s,i]) = 1
);

% Can only assign to open facilities
constraint forall(p in 1..n_ports, i in 1..n_locations)(
    port_assigned[p,i] <= facility_open[i]
);

constraint forall(s in 1..n_stores, i in 1..n_locations)(
    store_assigned[s,i] <= facility_open[i]
);

% Unreachable routes cannot carry supply or deliveries.
constraint forall(p in 1..n_ports, i in 1..n_locations where
    port_supply[p] > 0 /\ port_to_location_cost[p, i] < 0)(
    port_assigned[p, i] = 0
);
constraint forall(s in 1..n_stores)(shortage[s] <= store_demand[s]);
constraint forall(s in 1..n_stores, i in 1..n_locations where location_to_store_cost[i, s] < 0)(
    store_assigned[s, i] = 1 -> shortage[s] = store_demand[s]
);

% 3. FLOW CONSERVATION AT FACILITIES
% For each facility: Total inflow >= Total outflow
constraint forall(i in 1..n_locations)(
    % Total supply from ports assigned to this facility
    sum(p in 1..n_ports)(port_supply[p] * port_assigned[p,i])
    >=
    % Total demand from stores (minus shortages) assigned to this facility
    sum(s in 1..n_stores)((store_demand[s] - shortage[s]) * store_assigned[s,i])
);

% 4. DISTANCE CONSTRAINTS (Manhattan >= min_distance)

% Distance between any two open facilities (only post constraint if they're too close)
constraint forall(i, j in 1..n_locations where i < j /\ location_manhattan[i,j] < min_distance)(
    facility_open[i] + facility_open[j] <= 1
);

% Distance from any facility to any port it serves (only constrain close pairs)
constraint forall(p in 1..n_ports, i in 1..n_locations where port_to_location_manhattan[p,i] < min_distance)(
    port_assigned[p,i] = 0
);

% Distance from any facility to any store it serves (only constrain close pairs)
constraint forall(s in 1..n_stores, i in 1..n_locations where location_to_store_manhattan[i,s] < min_distance)(
    store_assigned[s,i] = 0
);

%=============================================================================%
% OBJECTIVE FUNCTION
%=============================================================================%

var int: total_setup_cost = sum(i in 1..n_locations)(
    setup_cost[i] * facility_open[i]
);

var int: total_transport_cost =
    % Port to facility transport
    sum(p in 1..n_ports, i in 1..n_locations)(
        port_supply[p] * port_to_location_cost[p,i] * port_assigned[p,i]
    ) +
    % Facility to store transport (actual delivered = demand - shortage)
    sum(s in 1..n_stores, i in 1..n_locations)(
        (store_demand[s] - shortage[s]) * location_to_store_cost[i,s] * store_assigned[s,i]
    );

var float: total_shortage_cost = sum(s in 1..n_stores)(
    shortage[s] * shortage_penalty
);

var float: total_cost = int2float(total_setup_cost + total_transport_cost) + total_shortage_cost;

% Search annotations for faster solving
solve
    :: int_search(facility_open, first_fail, indomain_min)
    :: int_search([port_assigned[p,i] | p in 1..n_ports, i in 1..n_locations], input_order, indomain_min)
    :: int_search([store_assigned[s,i] | s in 1..n_stores, i in 1..n_locations], input_order, indomain_min)
    minimize total_cost;

%=============================================================================%
% OUTPUT
%=============================================================================%

output [
    "===== SOLUTION =====\n",
    "Total Cost: ", show(total_cost), "\n",
    "  Setup Cost: ", show(total_setup_cost), "\n",
    "  Transport Cost: ", show(total_transport_cost), "\n",
    "  Shortage Cost: ", show(total_shortage_cost), "\n\n",

    "Number of Facilities: ", show(sum(i in 1..n_locations)(facility_open[i])), "\n\n",

    "Facility Locations:\n",
    show([i | i in 1..n_locations where facility_open[i] = 1]), "\n",

    "Setup Costs:\n",
    show([setup_cost[i] | i in 1..n_locations where facility_open[i] = 1]), "\n\n",

    "===== ASSIGNMENTS =====\n",
    "Port Assignments (port -> facility):\n",
    show([(p, i) | p in 1..n_ports, i in 1..n_locations where fix(port_assigned[p,i]) = 1]), "\n",

    "Store Assignments (store <- facility):\n",
    show([(s, i) | s in 1..n_stores, i in 1..n_locations where fix(store_assigned[s,i]) = 1]), "\n",

    "Store Shortages:\n",
    show([fix(shortage[s]) | s in 1..n_stores]), "\n"
];
