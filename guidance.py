def recommend_coach(coaches, passenger_position=1):
    available = []

    for coach in coaches:
        if coach["camera_status"] != "ONLINE":
            continue

        if coach["occupancy"] is None:
            continue

        if coach["occupancy"] > 90:
            continue

        distance = abs(coach["position"] - passenger_position)

        score = coach["occupancy"] + (distance * 5)

        available.append({
            "coach_id": coach["coach_id"],
            "passenger_count": coach["passenger_count"],
            "occupancy": coach["occupancy"],
            "crowd_status": coach["crowd_status"],
            "walking_distance": distance,
            "score": round(score, 2)
        })

    if not available:
        return None

    return min(available, key=lambda coach: coach["score"])
