from greedy import greedy_allocation
from dynamic_programming import dp_allocation

stations = [
    {
        "station_id": "A",
        "is_open": True,
        "max_bikes": 3,
        "probabilities": [0.8, 0.7, 0.2, 0.1]
    },
    {
        "station_id": "B",
        "is_open": True,
        "max_bikes": 3,
        "probabilities": [0.7, 0.4, 0.25, 0.1]
    },
    {
        "station_id": "C",
        "is_open": True,
        "max_bikes": 3,
        "probabilities": [0.4, 0.2, 0.1, 0.05]
    }
]

total_bikes = 2

print(stations)
print("Total available bikes:", total_bikes)


def calculate_cost(stations, allocation):
    total_cost = 0

    for station in stations:
        if station["is_open"]:
            station_id = station["station_id"]
            bikes = allocation[station_id]

            probability = station["probabilities"][bikes]

            total_cost += probability

    return total_cost

allocation = {
    "A": 0,
    "B": 0,
    "C": 0
}

cost = calculate_cost(stations, allocation)

print("Initial cost:", round(cost, 2))

allocation = {
    "A": 1,
    "B": 1,
    "C": 0
}

cost = calculate_cost(stations, allocation)

print("Cost after allocation:", round(cost, 2))


greedy_result = greedy_allocation(stations, total_bikes)

greedy_cost = calculate_cost(stations, greedy_result)

print("\nGreedy Algorithm Results:")
print("Allocation:", greedy_result)
print("Total allocated bikes:", sum(greedy_result.values()))
print("Greedy cost:", round(greedy_cost, 2))

dp_result = dp_allocation(stations, total_bikes)

dp_cost = calculate_cost(stations, dp_result)

print("\nDynamic Programming Results:")
print("Allocation:", dp_result)
print("Total allocated bikes:", sum(dp_result.values()))
print("DP cost:", round(dp_cost, 2))


print("\nTesting Different Bike Budgets:")

for budget in [0, 2, 5, 9, 20, 40]:
    greedy_result = greedy_allocation(stations, budget)
    dp_result = dp_allocation(stations, budget)

    greedy_cost = calculate_cost(stations, greedy_result)
    dp_cost = calculate_cost(stations, dp_result)

    print("\nAvailable bikes:", budget)

    print("Greedy allocation:", greedy_result)
    print("Greedy cost:", round(greedy_cost, 2))

    print("DP allocation:", dp_result)
    print("DP cost:", round(dp_cost, 2))


def validate_allocation(stations, allocation, total_bikes):
    #Check total bike budget
    if sum(allocation.values()) > total_bikes:
        return False

    for station in stations:
        station_id = station["station_id"]
        bikes = allocation[station_id]

        #Check non-negative allocation
        if bikes < 0:
            return False

        #Check station capacity
        if bikes > station["max_bikes"]:
            return False

        #Check closed stations
        if not station["is_open"] and bikes > 0:
            return False

    return True

print("\nAutomatic Validation:")

for budget in [0, 2, 5, 9, 20, 40]:
    greedy_result = greedy_allocation(stations, budget)
    dp_result = dp_allocation(stations, budget)

    greedy_cost = calculate_cost(stations, greedy_result)
    dp_cost = calculate_cost(stations, dp_result)

    assert validate_allocation(
        stations, greedy_result, budget
    )

    assert validate_allocation(
        stations, dp_result, budget
    )

    assert dp_cost <= greedy_cost + 1e-9

    print("Budget", budget, "- All tests passed")


    print("\nStation Closure Test:")

closed_stations = []

for station in stations:
    closed_stations.append(station.copy())

closed_stations[0]["is_open"] = False
closed_stations[0]["max_bikes"] = 0

budget = 2

greedy_result = greedy_allocation(closed_stations, budget)
dp_result = dp_allocation(closed_stations, budget)

print("Greedy allocation:", greedy_result)
print("DP allocation:", dp_result)

print("Greedy cost:",
      round(calculate_cost(closed_stations, greedy_result), 2))

print("DP cost:",
      round(calculate_cost(closed_stations, dp_result), 2))

assert greedy_result["A"] == 0
assert dp_result["A"] == 0

assert validate_allocation(
    closed_stations, greedy_result, budget
)

assert validate_allocation(
    closed_stations, dp_result, budget
)

print("Station closure test passed")

print("\nCapacity Constraint Test:")

limited_stations = []

for station in stations:
    limited_stations.append(station.copy())

limited_stations[0]["max_bikes"] = 0
limited_stations[1]["max_bikes"] = 1
limited_stations[2]["max_bikes"] = 2

budget = 10

greedy_result = greedy_allocation(limited_stations, budget)
dp_result = dp_allocation(limited_stations, budget)

print("Available bikes:", budget)
print("Greedy allocation:", greedy_result)
print("DP allocation:", dp_result)

print("Greedy unused bikes:",
      budget - sum(greedy_result.values()))

print("DP unused bikes:",
      budget - sum(dp_result.values()))

assert validate_allocation(
    limited_stations, greedy_result, budget
)

assert validate_allocation(
    limited_stations, dp_result, budget
)

assert sum(greedy_result.values()) == 3
assert sum(dp_result.values()) == 3

print("Capacity constraint test passed")

import random

print("\nGenerating 20 Mock Stations:")

random.seed(42)

large_stations = []

for i in range(20):
    station_id = "JC" + str(i + 1).zfill(3)

    max_bikes = random.randint(2, 8)

    initial_probability = random.uniform(0.4, 0.95)

    probabilities = [round(initial_probability, 3)]

    for k in range(max_bikes):
        reduction = random.uniform(0.02, 0.2)

        next_probability = max(
            0, probabilities[-1] - reduction
        )

        probabilities.append(round(next_probability, 3))

    station = {
        "station_id": station_id,
        "is_open": True,
        "max_bikes": max_bikes,
        "probabilities": probabilities
    }

    large_stations.append(station)

print("Number of stations:", len(large_stations))
print("Example station:", large_stations[0])

print("\nFull Scale Testing:")

for budget in [0, 20, 40]:
    greedy_result = greedy_allocation(
        large_stations, budget
    )

    dp_result = dp_allocation(
        large_stations, budget
    )

    greedy_cost = calculate_cost(
        large_stations, greedy_result
    )

    dp_cost = calculate_cost(
        large_stations, dp_result
    )

    print("\nAvailable bikes:", budget)

    print("Greedy allocated bikes:",
          sum(greedy_result.values()))

    print("Greedy cost:", round(greedy_cost, 3))

    print("DP allocated bikes:",
          sum(dp_result.values()))

    print("DP cost:", round(dp_cost, 3))

    assert validate_allocation(
        large_stations, greedy_result, budget
    )

    assert validate_allocation(
        large_stations, dp_result, budget
    )

    assert dp_cost <= greedy_cost + 1e-9

    print("All tests passed")