from collections import deque

METRO_LINES = {
    "Purple Line": [
        "Challaghatta", "Kengeri", "Kengeri Bus Terminal", "Pattanagere",
        "Jnanabharathi", "Rajarajeshwari Nagar", "Nayandahalli", "Mysuru Road",
        "Deepanjali Nagar", "Attiguppe", "Vijayanagar", "Hosahalli",
        "Magadi Road", "KSR City Railway Stn.", "Kempegowda Stn., Majestic",
        "Central College", "Vidhana Soudha", "Cubbon Park",
        "Mahatma Gandhi Road", "Trinity", "Halasuru", "Indiranagar",
        "Swami Vivekananda Road", "Baiyappanahalli", "Benniganahalli",
        "KR Pura", "Singayyanapalya", "Garudacharpalya", "Hoodi",
        "Seetharam Palya", "Kundalahalli", "Nallurhalli",
        "Sri Sathya Sai Hospital", "Pattandur Agrahara",
        "Kadugodi Tree Park", "Channasandra (Hopefarm)", "Whitefield (Kadugodi)",
    ],
    "Green Line": [
        "Madavara", "Chikkabidarakallu", "Manjunathanagar", "Nagasandra",
        "Dasarahalli", "Jalahalli", "Peenya Industry", "Peenya",
        "Goraguntepalya", "Yeshwantpur", "Sandal Soap Factory", "Mahalakshmi",
        "Rajajinagar", "Kuvempu Road", "Srirampura", "Sampige Road",
        "Kempegowda Stn., Majestic", "Chickpete", "Krishna Rajendra Market",
        "National College", "Lalbagh", "South End Circle", "Jayanagar",
        "Rashtreeya Vidyalaya Road", "Banashankari", "Jayaprakash Nagar",
        "Yelachenahalli", "Konanakunte Cross", "Doddakallasandra",
        "Vajarahalli", "Thalaghattapura", "Silk Institute",
    ],
    "Yellow Line": [
        "Rashtreeya Vidyalaya Road", "Ragigudda", "Jayadeva Hospital",
        "BTM Layout", "Central Silk Board", "Bommanahalli", "Hongasandra",
        "Kudlu Gate", "Singasandra", "Hosa Road", "Beratena Agrahara",
        "Electronic City", "Konnapana Agrahara", "Huskur Road",
        "Hebbagodi", "Bommasandra",
    ],
    "Pink Line": [
        "Kalena Agrahara", "Hulimavu", "IIM Bangalore", "JP Nagar 4th Phase",
        "Jayadeva Hospital", "Tavarekere", "Dairy Circle", "Lakkasandra",
        "Langford Town", "Rashtriya Military School", "Mahatma Gandhi Road",
        "Shivajinagar", "Cantonment", "Pottery Town", "Tannery Road",
        "Venkateshpura", "Kadugundanahalli", "Nagawara",
    ],
    "Blue Line": [
        "Central Silk Board", "HSR Layout", "Agara Lake", "Iblur",
        "Bellandur", "Kadubeesanahalli", "Devarabeesanahalli", "Marathahalli",
        "ISRO (Karthik Nagar)", "Doddanekundi", "DRDO Sports Complex",
        "Mahadevapura", "KR Pura", "Kasturinagar", "Horamavu", "HRBR Layout",
        "Kalyan Nagar", "HBR Layout", "Nagawara", "Veerannapalya",
        "Kempapura", "Hebbal", "Kodigehalli", "Jakkur Cross", "Yelahanka",
        "Bagalur Cross", "Bettahalasuru", "Doddajala", "Airport City",
        "Kempegowda International Airport",
    ],
}

# Map legacy DB station IDs to Metro Map 2025 names
LEGACY_ID_MAP = {
    "S01": "Kempegowda Stn., Majestic",
    "S02": "Central College",
    "S03": "Vidhana Soudha",
    "S04": "Cubbon Park",
    "S05": "Mahatma Gandhi Road",
}


def build_station_graph():
    adj = {}
    station_lines = {}
    for line_name, stops in METRO_LINES.items():
        for i, name in enumerate(stops):
            station_lines.setdefault(name, []).append(line_name)
            adj.setdefault(name, [])
            if i > 0:
                adj[name].append((stops[i - 1], line_name))
            if i < len(stops) - 1:
                adj[name].append((stops[i + 1], line_name))
    return adj, station_lines


ADJACENCY, STATION_LINES = build_station_graph()
ALL_STATIONS = sorted(STATION_LINES.keys())


def resolve_station_name(value):
    if value in LEGACY_ID_MAP:
        return LEGACY_ID_MAP[value]
    return value


def find_shortest_path(start_name, end_name):
    if start_name not in ADJACENCY or end_name not in ADJACENCY:
        return None, []
    if start_name == end_name:
        return [start_name], STATION_LINES.get(start_name, [])[:1]

    queue = deque([(start_name, [start_name], [])])
    visited = {start_name}

    while queue:
        curr, path, lines_used = queue.popleft()
        for nxt, line_name in ADJACENCY[curr]:
            if nxt in visited:
                continue
            new_path = path + [nxt]
            new_lines = lines_used if (lines_used and lines_used[-1] == line_name) else lines_used + [line_name]
            if nxt == end_name:
                return new_path, new_lines
            visited.add(nxt)
            queue.append((nxt, new_path, new_lines))

    return None, []


def estimate_fare_inr(stops):
    if stops <= 0:
        return 0
    if stops <= 2:
        return 10
    if stops <= 4:
        return 20
    if stops <= 7:
        return 30
    if stops <= 10:
        return 40
    if stops <= 14:
        return 50
    return 60
