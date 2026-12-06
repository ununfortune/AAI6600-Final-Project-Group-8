def greedy_allocation(stations, total_bikes):
    allocation = {}

    for station in stations:
        station_id = station["station_id"]
        allocation[station_id] = 0

    for i in range(total_bikes):
        best_station = None
        best_gain = 0

        for station in stations:
            station_id = station["station_id"]

            if not station["is_open"]:
                continue

            current_bikes = allocation[station_id]
            max_bikes = station["max_bikes"]

            if current_bikes >= max_bikes:
                continue

            probabilities = station["probabilities"]

            current_probability = probabilities[current_bikes]
            next_probability = probabilities[current_bikes + 1]

            gain = current_probability - next_probability

            if gain > best_gain:
                best_gain = gain
                best_station = station_id

        if best_station is None:
            break

        allocation[best_station] += 1

    return allocation