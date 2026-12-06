def dp_allocation(stations, total_bikes):
    n = len(stations)

    dp = []

    for i in range(n + 1):
        dp.append([float("inf")] * (total_bikes + 1))

    choices = []

    for i in range(n + 1):
        choices.append([0] * (total_bikes + 1))

    for b in range(total_bikes + 1):
        dp[0][b] = 0

    for i in range(1, n + 1):
        station = stations[i - 1]

        max_bikes = station["max_bikes"]
        probabilities = station["probabilities"]

        if not station["is_open"]:
            max_bikes = 0
            probabilities = [0]

        for b in range(total_bikes + 1):
            limit = min(max_bikes, b)

            for k in range(limit + 1):
                cost = dp[i - 1][b - k] + probabilities[k]

                if cost < dp[i][b]:
                    dp[i][b] = cost
                    choices[i][b] = k

    allocation = {}
    remaining = total_bikes

    for i in range(n, 0, -1):
        station_id = stations[i - 1]["station_id"]

        k = choices[i][remaining]

        allocation[station_id] = k

        remaining -= k

    return allocation