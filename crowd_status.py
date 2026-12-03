def stabilize_status(occupancy, previous=None):
    if occupancy > 90:
        return "CRITICAL"

    if previous == "CRITICAL" and occupancy > 85:
        return "CRITICAL"

    if occupancy > 70:
        return "HIGH"

    if previous == "HIGH" and occupancy > 65:
        return "HIGH"

    if occupancy > 40:
        return "MODERATE"

    if previous == "MODERATE" and occupancy > 35:
        return "MODERATE"

    return "LOW"
