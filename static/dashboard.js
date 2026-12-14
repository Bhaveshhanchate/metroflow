const coachFilter = document.getElementById("coachFilter");
const limitFilter = document.getElementById("limitFilter");
const statusFilter = document.getElementById("statusFilter");
const refreshToggle = document.getElementById("refreshToggle");
const exportCsvBtn = document.getElementById("exportCsvBtn");
const alertBanner = document.getElementById("alertBanner");
const dismissAlertBtn = document.getElementById("dismissAlert");
const viewMoreRecordsBtn = document.getElementById("viewMoreRecordsBtn");
const fromStationSelect = document.getElementById("fromStationSelect");
const toStationSelect = document.getElementById("toStationSelect");
const swapStationsBtn = document.getElementById("swapStationsBtn");

let chartMetric = "passengers";
let autoRefreshEnabled = true;
let alertDismissedForId = null;
let visibleRecordLimit = 5;
let selectedPlatformPosition = 1;
let latestRecords = [];
let crowdChart = null;

function formatTime(timestamp) {
    return new Date(timestamp.replace(" ", "T") + "Z").toLocaleString("en-IN", {
        timeZone: "Asia/Kolkata"
    });
}

function formatShortTime(timestamp) {
    return new Date(timestamp.replace(" ", "T") + "Z").toLocaleTimeString("en-IN", {
        timeZone: "Asia/Kolkata",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit"
    });
}

function statusColor(status) {
    switch ((status || "").toUpperCase()) {
        case "LOW": return "#16a34a";
        case "MODERATE": return "#ca8a04";
        case "HIGH": return "#ea580c";
        case "CRITICAL": return "#dc2626";
        default: return "#0284c7";
    }
}

function updateCoachOptions(coaches) {
    if (!Array.isArray(coaches)) return;
    const current = coachFilter.value;
    const existing = new Set(Array.from(coachFilter.options).map(o => o.value));

    coaches.forEach(c => {
        if (!existing.has(c)) {
            const opt = document.createElement("option");
            opt.value = c;
            opt.textContent = `Coach ${c}`;
            coachFilter.appendChild(opt);
        }
    });

    if (current && Array.from(coachFilter.options).some(o => o.value === current)) {
        coachFilter.value = current;
    }
}

function updateAlertBanner(latest) {
    if (!latest) {
        alertBanner.classList.add("hidden");
        return;
    }

    const st = (latest.crowd_status || "").toUpperCase();
    if ((st === "HIGH" || st === "CRITICAL") && alertDismissedForId !== latest.id) {
        alertBanner.classList.remove("hidden");
        alertBanner.classList.toggle("critical-alert", st === "CRITICAL");
        document.getElementById("alertLevel").textContent = st;
        document.getElementById("alertMessage").textContent =
            `Coach ${latest.coach_id} is at ${latest.occupancy.toFixed(1)}% occupancy (${latest.passenger_count}/${latest.capacity} passengers).`;
    } else {
        alertBanner.classList.add("hidden");
    }
}

dismissAlertBtn.addEventListener("click", () => {
    if (latestRecords.length > 0) {
        alertDismissedForId = latestRecords[0].id;
    }
    alertBanner.classList.add("hidden");
});

function renderTable(records) {
    const tbody = document.getElementById("records");
    tbody.replaceChildren();

    const filterStatus = statusFilter.value;
    const filtered = filterStatus === "ALL"
        ? records
        : records.filter(r => (r.crowd_status || "").toUpperCase() === filterStatus);

    if (filtered.length === 0) {
        const row = tbody.insertRow();
        const cell = row.insertCell();
        cell.colSpan = 6;
        cell.className = "empty-cell";
        cell.textContent = "No matching crowd records found.";
        viewMoreRecordsBtn.classList.add("hidden");
        return;
    }

    const visibleRows = filtered.slice(0, visibleRecordLimit);
    if (filtered.length <= 5) {
        viewMoreRecordsBtn.classList.add("hidden");
    } else {
        viewMoreRecordsBtn.classList.remove("hidden");
        if (visibleRecordLimit < filtered.length) {
            const remaining = filtered.length - visibleRecordLimit;
            viewMoreRecordsBtn.textContent = `View More (${remaining} more)`;
        } else {
            viewMoreRecordsBtn.textContent = "Show Less";
        }
    }

    visibleRows.forEach(item => {
        const row = tbody.insertRow();
        const stLower = (item.crowd_status || "").toLowerCase();
        const occVal = Math.min(100, Math.max(0, item.occupancy));
        const barColor = statusColor(item.crowd_status);

        const cCoach = row.insertCell();
        cCoach.textContent = item.coach_id;

        const cPass = row.insertCell();
        cPass.textContent = item.passenger_count;

        const cCap = row.insertCell();
        cCap.textContent = item.capacity;

        const cOcc = row.insertCell();
        const occWrap = document.createElement("div");
        occWrap.className = "occ-cell";
        const miniBar = document.createElement("div");
        miniBar.className = "mini-bar";
        const miniFill = document.createElement("div");
        miniFill.className = "mini-bar-fill";
        miniFill.style.width = `${occVal}%`;
        miniFill.style.background = barColor;
        miniBar.appendChild(miniFill);
        const occText = document.createElement("span");
        occText.textContent = `${item.occupancy.toFixed(1)}%`;
        occWrap.appendChild(miniBar);
        occWrap.appendChild(occText);
        cOcc.appendChild(occWrap);

        const cStatus = row.insertCell();
        const pill = document.createElement("span");
        pill.className = `pill ${stLower}`;
        pill.textContent = item.crowd_status;
        cStatus.appendChild(pill);

        const cTime = row.insertCell();
        cTime.textContent = formatTime(item.timestamp);
    });
}

function formatHourBucket(timestamp) {
    const d = new Date(timestamp.replace(" ", "T") + "Z");
    const istKey = d.toLocaleString("en-CA", {
        timeZone: "Asia/Kolkata",
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        hour12: false
    });
    const label = d.toLocaleTimeString("en-IN", {
        timeZone: "Asia/Kolkata",
        hour: "numeric",
        hour12: true
    });
    return { key: istKey, label };
}

function aggregateByHour(records) {
    const ordered = [...records].reverse();
    const buckets = new Map();

    ordered.forEach(item => {
        const { key, label } = formatHourBucket(item.timestamp);
        if (!buckets.has(key)) {
            buckets.set(key, { label, passSum: 0, occSum: 0, count: 0 });
        }
        const b = buckets.get(key);
        b.passSum += item.passenger_count;
        b.occSum += item.occupancy;
        b.count += 1;
    });

    return Array.from(buckets.values()).map(b => ({
        label: b.label,
        passengers: Number((b.passSum / b.count).toFixed(1)),
        occupancy: Number((b.occSum / b.count).toFixed(1))
    }));
}

function renderCharts(records) {
    const textColor = "#a1a1aa";
    const gridColor = "#262626";
    const lineColor = "#38bdf8";
    const fillColor = "rgba(56, 189, 248, 0.16)";

    const hourly = aggregateByHour(records);
    const labels = hourly.map(item => item.label);
    const values = hourly.map(item =>
        chartMetric === "occupancy" ? item.occupancy : item.passengers
    );
    const datasetLabel = chartMetric === "occupancy" ? "Avg Occupancy (%)" : "Avg Passengers";

    if (!crowdChart) {
        crowdChart = new Chart(document.getElementById("crowdChart"), {
            type: "line",
            data: {
                labels,
                datasets: [{
                    label: datasetLabel,
                    data: values,
                    borderColor: lineColor,
                    backgroundColor: fillColor,
                    fill: true,
                    tension: 0.35,
                    pointRadius: 3.5,
                    pointHoverRadius: 6,
                    borderWidth: 2.5
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                animation: { duration: 450 },
                scales: {
                    y: {
                        beginAtZero: true,
                        suggestedMax: chartMetric === "occupancy" ? 100 : 20,
                        ticks: { color: textColor, precision: chartMetric === "occupancy" ? 1 : 0 },
                        grid: { color: gridColor }
                    },
                    x: {
                        ticks: { color: textColor, maxTicksLimit: 8 },
                        grid: { color: gridColor }
                    }
                },
                plugins: {
                    legend: { labels: { color: textColor } }
                }
            }
        });
    } else {
        crowdChart.data.labels = labels;
        crowdChart.data.datasets[0].label = datasetLabel;
        crowdChart.data.datasets[0].data = values;
        crowdChart.data.datasets[0].borderColor = lineColor;
        crowdChart.data.datasets[0].backgroundColor = fillColor;
        crowdChart.options.scales.y.suggestedMax = chartMetric === "occupancy" ? 100 : 20;
        crowdChart.options.scales.y.ticks.color = textColor;
        crowdChart.options.scales.y.ticks.precision = chartMetric === "occupancy" ? 1 : 0;
        crowdChart.options.scales.x.ticks.color = textColor;
        crowdChart.options.scales.x.grid.color = gridColor;
        crowdChart.options.scales.y.grid.color = gridColor;
        crowdChart.options.plugins.legend.labels.color = textColor;
        crowdChart.update();
    }
}

function renderTrainStatus(trainData) {
    const routeEl = document.getElementById("trainRouteLabel");
    const titleEl = document.getElementById("trainTitle");
    const simBadge = document.getElementById("simBadge");
    const statusBadge = document.getElementById("trainStatusBadge");
    const currEl = document.getElementById("currentStation");
    const nextEl = document.getElementById("nextStation");
    if (!routeEl || !titleEl || !statusBadge || !currEl || !nextEl) return;

    if (!trainData || trainData.error) {
        routeEl.textContent = "ROUTE --";
        titleEl.childNodes[0].textContent = "Train -- ";
        if (simBadge) simBadge.classList.add("hidden");
        statusBadge.textContent = "UNAVAILABLE";
        statusBadge.className = "pill no-data";
        currEl.textContent = "--";
        nextEl.textContent = "--";
        return;
    }

    routeEl.textContent = (trainData.route || "METRO LINE").toUpperCase();
    titleEl.childNodes[0].textContent = `Train ${trainData.train_id || "--"} `;
    if (simBadge) simBadge.classList.toggle("hidden", !trainData.simulation);

    const st = (trainData.status || "IDLE").toUpperCase();
    statusBadge.textContent = st;
    const stClass = st === "ARRIVED" || st === "BOARDING" || st === "IN_TRANSIT"
        ? "low"
        : st === "DELAYED"
            ? "high"
            : "no-data";
    statusBadge.className = `pill ${stClass}`;

    currEl.textContent = trainData.current_station || "--";
    nextEl.textContent = trainData.next_station || "Terminus";
}

function renderTrainEvents(eventsData) {
    const boardedEl = document.getElementById("latestBoarded");
    const alightedEl = document.getElementById("latestAlighted");
    const eventTypeEl = document.getElementById("latestEventType");
    const listEl = document.getElementById("stationEventsList");
    if (!boardedEl || !alightedEl || !eventTypeEl || !listEl) return;

    const events = eventsData && Array.isArray(eventsData.events) ? eventsData.events : [];
    listEl.replaceChildren();

    if (events.length === 0) {
        boardedEl.textContent = "+0";
        alightedEl.textContent = "-0";
        eventTypeEl.textContent = "NO EVENTS";
        return;
    }

    const latest = events[0];
    boardedEl.textContent = `+${latest.boarded ?? 0}`;
    alightedEl.textContent = `-${latest.alighted ?? 0}`;
    eventTypeEl.textContent = (latest.event_type || "--").toUpperCase();

    events.slice(0, 3).forEach(ev => {
        const row = document.createElement("div");
        row.className = "event-row";

        const st = document.createElement("span");
        st.className = "event-station";
        st.textContent = `${ev.station_name} (${ev.event_type})`;

        const meta = document.createElement("span");
        meta.className = "event-meta";
        meta.textContent = `+${ev.boarded ?? 0} / -${ev.alighted ?? 0}`;

        row.appendChild(st);
        row.appendChild(meta);
        listEl.appendChild(row);
    });
}

function renderAlertsPanel(alertsData) {
    const countBadge = document.getElementById("activeAlertsCount");
    const listEl = document.getElementById("alertsList");
    if (!countBadge || !listEl) return;

    const activeCount = alertsData && typeof alertsData.active_count === "number"
        ? alertsData.active_count
        : 0;
    const alerts = alertsData && Array.isArray(alertsData.alerts) ? alertsData.alerts : [];

    countBadge.textContent = `${activeCount} ACTIVE`;
    countBadge.className = `pill ${activeCount > 0 ? "critical" : "no-data"}`;
    const navBadge = document.getElementById("navAlertBadge");
    if (navBadge) {
        navBadge.textContent = String(activeCount);
        navBadge.classList.toggle("hidden", activeCount <= 0);
    }
    listEl.replaceChildren();

    if (alerts.length === 0) {
        const empty = document.createElement("p");
        empty.className = "empty-inline";
        empty.textContent = "No crowd alerts recorded.";
        listEl.appendChild(empty);
        return;
    }

    alerts.slice(0, 6).forEach(al => {
        const row = document.createElement("div");
        row.className = "alert-row";

        const main = document.createElement("div");
        main.className = "alert-row-main";

        const title = document.createElement("span");
        title.className = "alert-row-title";
        title.textContent = `Coach ${al.coach_id} \u2022 ${al.occupancy.toFixed(1)}% (${al.crowd_status})`;

        const timeEl = document.createElement("span");
        timeEl.className = "alert-row-time";
        timeEl.textContent = al.timestamp ? formatTime(al.timestamp) : "--";

        main.appendChild(title);
        main.appendChild(timeEl);

        const pill = document.createElement("span");
        const stLower = (al.status || "ACTIVE").toUpperCase() === "ACTIVE" ? "critical" : "low";
        pill.className = `pill ${stLower}`;
        pill.textContent = (al.status || "ACTIVE").toUpperCase();

        row.appendChild(main);
        row.appendChild(pill);
        listEl.appendChild(row);
    });
}

function renderSuggestedCoach(guidanceData, fallbackSuggested) {
    const titleEl = document.getElementById("suggestedCoachTitle");
    const statusEl = document.getElementById("suggestedCoachStatus");
    const metaEl = document.getElementById("suggestedCoachMeta");
    const seatsEl = document.getElementById("suggestedSeats");
    const standingEl = document.getElementById("suggestedStanding");
    const progressEl = document.getElementById("suggestedCoachProgress");
    if (!titleEl || !statusEl || !metaEl || !progressEl) return;

    const rec = guidanceData && guidanceData.recommended_coach
        ? guidanceData.recommended_coach
        : fallbackSuggested;

    if (!rec) {
        titleEl.textContent = "No Coach Available";
        statusEl.textContent = "NO DATA";
        statusEl.className = "pill no-data";
        metaEl.textContent = (guidanceData && guidanceData.message) || "Waiting for online coach telemetry...";
        if (seatsEl) seatsEl.textContent = "--/--";
        if (standingEl) standingEl.textContent = "--/--";
        progressEl.style.width = "0%";
        progressEl.style.background = "var(--border)";
        return;
    }

    titleEl.textContent = `Coach ${rec.coach_id}`;
    const stLower = (rec.crowd_status || "").toLowerCase();
    statusEl.textContent = rec.crowd_status;
    statusEl.className = `pill ${stLower}`;

    const walkText = typeof rec.walking_distance === "number"
        ? `Walk ${rec.walking_distance} coach(es)`
        : "Lowest crowd";
    const capText = rec.capacity ? `/${rec.capacity}` : "";
    const staleText = rec.stale ? " \u2022 Last recorded" : "";
    metaEl.textContent = `${rec.passenger_count}${capText} pax \u2022 ${rec.occupancy.toFixed(1)}% \u2022 ${walkText}${staleText}`;
    if (seatsEl && typeof rec.seats_available === "number") {
        seatsEl.textContent = `${rec.seats_available}/${rec.seats_total} free`;
    }
    if (standingEl && typeof rec.standing_available === "number") {
        standingEl.textContent = `${rec.standing_available}/${rec.standing_total} free`;
    }
    const occVal = Math.min(100, Math.max(0, rec.occupancy));
    progressEl.style.width = `${occVal}%`;
    progressEl.style.background = statusColor(rec.crowd_status);
}

function renderCoachCards(coachesDetail, suggestedCoachId, camerasList) {
    const grid = document.getElementById("coachGrid");
    const camSummaryTag = document.getElementById("cameraSummaryTag");
    if (!grid || !Array.isArray(coachesDetail)) return;
    grid.replaceChildren();

    const camByCoach = new Map();
    let onlineCount = 0;
    if (Array.isArray(camerasList)) {
        camerasList.forEach(cam => {
            camByCoach.set(cam.coach_id, cam);
            if ((cam.status || "").toUpperCase() === "ONLINE") {
                onlineCount += 1;
            }
        });
    }
    if (camSummaryTag) {
        camSummaryTag.textContent = `${onlineCount}/${coachesDetail.length} CAM ONLINE`;
    }

    const selectedCoach = coachFilter.value;

    coachesDetail.forEach(item => {
        const tile = document.createElement("button");
        tile.type = "button";
        tile.className = `coach-tile${selectedCoach === item.coach_id ? " active" : ""}`;
        tile.addEventListener("click", () => {
            coachFilter.value = coachFilter.value === item.coach_id ? "ALL" : item.coach_id;
            if (fromStationSelect && toStationSelect) {
                fromStationSelect.addEventListener("change", updateJourneyPlan);
                toStationSelect.addEventListener("change", updateJourneyPlan);
            }

            if (swapStationsBtn && fromStationSelect && toStationSelect) {
                swapStationsBtn.addEventListener("click", () => {
                    const tmp = fromStationSelect.value;
                    fromStationSelect.value = toStationSelect.value;
                    toStationSelect.value = tmp;
                    updateJourneyPlan();
                });
            }

            const checkRouteBtn = document.getElementById("checkRouteBtn");
            if (checkRouteBtn) {
                checkRouteBtn.addEventListener("click", async () => {
                    await Promise.all([updateJourneyPlan(), refreshDashboard()]);
                    const trainCard = document.getElementById("trainCard");
                    if (trainCard) {
                        trainCard.scrollIntoView({ behavior: "smooth", block: "start" });
                    }
                });
            }

            loadStationsAndJourney();
            refreshDashboard();
        });

        const top = document.createElement("div");
        top.className = "coach-tile-top";

        const idEl = document.createElement("span");
        idEl.className = "coach-id";
        idEl.textContent = `Coach ${item.coach_id}`;
        if (suggestedCoachId && item.coach_id === suggestedCoachId) {
            const best = document.createElement("span");
            best.className = "best-tag";
            best.textContent = "BEST";
            idEl.appendChild(best);
        }

        const stRaw = (item.crowd_status || "NO DATA").toUpperCase();
        const stClass = stRaw === "NO DATA" ? "no-data" : stRaw.toLowerCase();
        const pill = document.createElement("span");
        pill.className = `pill ${stClass}`;
        pill.textContent = stRaw;

        top.appendChild(idEl);
        top.appendChild(pill);

        const metrics = document.createElement("div");
        metrics.className = "coach-metrics";

        const passEl = document.createElement("span");
        passEl.className = "coach-pass";
        passEl.textContent = item.has_data
            ? `${item.passenger_count}/${item.capacity} pax`
            : `--/${item.capacity} pax`;

        const occEl = document.createElement("span");
        occEl.className = "coach-occ";
        occEl.textContent = item.has_data ? `${item.occupancy.toFixed(1)}%` : "--%";

        metrics.appendChild(passEl);
        metrics.appendChild(occEl);

        const track = document.createElement("div");
        track.className = "progress-track";
        const fill = document.createElement("div");
        fill.className = "progress-fill";
        const occVal = item.has_data ? Math.min(100, Math.max(0, item.occupancy)) : 0;
        fill.style.width = `${occVal}%`;
        fill.style.background = item.has_data ? statusColor(item.crowd_status) : "var(--border)";
        track.appendChild(fill);

        const spaceRow = document.createElement("div");
        spaceRow.className = "coach-space-row";
        const seatsSpan = document.createElement("span");
        seatsSpan.textContent = item.has_data
            ? `Seats: ${item.seats_available}/${item.seats_total}`
            : `Seats: --/${item.seats_total || 12}`;
        const standSpan = document.createElement("span");
        standSpan.textContent = item.has_data
            ? `Stand: ${item.standing_available}/${item.standing_total}`
            : `Stand: --/${item.standing_total || 8}`;
        spaceRow.appendChild(seatsSpan);
        spaceRow.appendChild(standSpan);

        const camInfo = camByCoach.get(item.coach_id);
        const camStatus = ((camInfo && camInfo.status) || item.camera_status || "OFFLINE").toUpperCase();
        const camRow = document.createElement("div");
        camRow.className = "coach-cam-row";

        const camLabel = document.createElement("span");
        camLabel.textContent = camInfo ? camInfo.camera_id : `CAM-${item.coach_id}`;

        const camPill = document.createElement("span");
        camPill.className = "cam-pill";
        const dot = document.createElement("span");
        dot.className = `cam-dot ${camStatus === "ONLINE" ? "online" : camStatus === "NOT_STARTED" ? "not-started" : ""}`;
        const camText = document.createElement("span");
        camText.textContent = camStatus.replace("_", " ");
        camPill.appendChild(dot);
        camPill.appendChild(camText);

        camRow.appendChild(camLabel);
        camRow.appendChild(camPill);

        tile.appendChild(top);
        tile.appendChild(metrics);
        tile.appendChild(track);
        tile.appendChild(spaceRow);
        tile.appendChild(camRow);
        grid.appendChild(tile);
    });
}

async function loadStationsAndJourney() {
    if (!fromStationSelect || !toStationSelect) return;
    const data = await fetchJsonSafe("/api/stations");
    if (!data || !Array.isArray(data.stations) || data.stations.length === 0) return;

    if (fromStationSelect.options.length === 0) {
        data.stations.forEach((st, idx) => {
            const optFrom = document.createElement("option");
            optFrom.value = st.station_id;
            optFrom.textContent = st.station_name;
            fromStationSelect.appendChild(optFrom);

            const optTo = document.createElement("option");
            optTo.value = st.station_id;
            optTo.textContent = st.station_name;
            toStationSelect.appendChild(optTo);

            if (st.station_id === "Kempegowda Stn., Majestic") fromStationSelect.value = st.station_id;
            if (st.station_id === "Mahatma Gandhi Road") toStationSelect.value = st.station_id;
        });
        if (!fromStationSelect.value && data.stations[0]) fromStationSelect.value = data.stations[0].station_id;
        if (!toStationSelect.value && data.stations[1]) toStationSelect.value = data.stations[1].station_id;
    }
    await updateJourneyPlan();
}

async function updateJourneyPlan() {
    if (!fromStationSelect || !toStationSelect) return;
    const fromId = fromStationSelect.value;
    const toId = toStationSelect.value;
    if (!fromId || !toId) return;

    const plan = await fetchJsonSafe(
        `/api/journey?from=${encodeURIComponent(fromId)}&to=${encodeURIComponent(toId)}`
    );
    if (!plan || plan.error) return;

    document.getElementById("journeyStops").textContent =
        plan.stops === 0 ? "Same" : `${plan.stops} stop${plan.stops > 1 ? "s" : ""}`;
    document.getElementById("journeyTime").textContent = `${plan.estimated_minutes} min`;
    document.getElementById("journeyFare").textContent = `\u20B9${plan.fare_inr}`;

    const platformLabel = document.getElementById("suggestedPlatformLabel");
    if (platformLabel && plan.platform) {
        const dirText = plan.direction ? ` \u2022 ${plan.direction.toUpperCase()}` : "";
        platformLabel.textContent = `PLATFORM ${plan.platform}${dirText}`;
    }

    const etaEl = document.getElementById("upcomingEtaText");
    if (etaEl && plan.upcoming_eta) {
        etaEl.textContent = `Upcoming Metro: ${plan.upcoming_eta}`;
    }

    const pathEl = document.getElementById("journeyPath");
    if (pathEl && Array.isArray(plan.path)) {
        pathEl.replaceChildren();
        plan.path.forEach((name, idx) => {
            const chip = document.createElement("span");
            chip.className = "path-chip";
            chip.textContent = name;
            pathEl.appendChild(chip);
            if (idx < plan.path.length - 1) {
                const sep = document.createElement("span");
                sep.className = "path-sep";
                sep.textContent = "\u2192";
                pathEl.appendChild(sep);
            }
        });
    }
}

async function fetchJsonSafe(url) {
    try {
        const res = await fetch(url, { cache: "no-store" });
        if (!res.ok) return null;
        return await res.json();
    } catch {
        return null;
    }
}

async function refreshDashboard() {
    const camera = document.getElementById("cameraStatus");
    const cameraDot = document.getElementById("cameraDot");
    const coach = coachFilter.value;
    const limit = limitFilter.value;
    const qs = `coach_id=${encodeURIComponent(coach)}&limit=${encodeURIComponent(limit)}`;

    try {
        const [crowdRes, summaryRes, trainData, eventsData, alertsData, camerasData, guidanceData] =
            await Promise.all([
                fetch(`/api/crowd?${qs}`, { cache: "no-store" }),
                fetch(`/api/summary?${qs}`, { cache: "no-store" }),
                fetchJsonSafe("/api/train/status"),
                fetchJsonSafe("/api/train/events"),
                fetchJsonSafe("/api/alerts"),
                fetchJsonSafe("/api/cameras"),
                fetchJsonSafe(`/api/guidance?position=${selectedPlatformPosition}`)
            ]);

        if (!crowdRes.ok || !summaryRes.ok) {
            throw new Error("API unavailable");
        }

        const data = await crowdRes.json();
        const summary = await summaryRes.json();

        renderTrainStatus(trainData);
        renderTrainEvents(eventsData);
        renderAlertsPanel(alertsData);

        latestRecords = data;
        updateCoachOptions(summary.coaches);

        const activeRec = (guidanceData && guidanceData.recommended_coach) || summary.suggested_coach;
        renderSuggestedCoach(guidanceData, summary.suggested_coach);
        renderCoachCards(
            summary.coaches_detail,
            activeRec ? activeRec.coach_id : null,
            camerasData ? camerasData.cameras : null
        );

        document.getElementById("peakOccupancy").textContent = `${summary.peak_occupancy.toFixed(1)}%`;
        document.getElementById("avgOccupancy").textContent = `${summary.avg_occupancy.toFixed(1)}%`;
        document.getElementById("avgPassengers").textContent = summary.avg_passengers;
        document.getElementById("totalReadings").textContent = summary.total_readings;

        if (data.length === 0) {
            document.getElementById("coach").textContent = coach === "ALL" ? "--" : coach;
            document.getElementById("coachMeta").textContent = "No readings yet";
            document.getElementById("capacityTag").textContent = "CAP --";
            document.getElementById("passengers").textContent = "--";
            document.getElementById("passengerProgress").style.width = "0%";
            document.getElementById("occupancy").textContent = "--%";
            document.getElementById("occupancyMeta").textContent = "Avg --% \u2022 Peak --%";
            const statusEl = document.getElementById("status");
            statusEl.textContent = "NO DATA";
            statusEl.className = "status-badge";
            document.getElementById("lastUpdated").textContent = "--";
            camera.textContent = "NO DATA";
            camera.className = "status-text offline";
            cameraDot.classList.remove("online");
            updateAlertBanner(null);
            renderTable([]);
            renderCharts([]);
            return;
        }

        const latest = data[0];

        document.getElementById("coach").textContent = latest.coach_id;
        document.getElementById("coachMeta").textContent =
            `${summary.coaches.length} coach(es) recorded`;

        document.getElementById("capacityTag").textContent = `CAP ${latest.capacity}`;
        document.getElementById("passengers").textContent =
            `${latest.passenger_count}/${latest.capacity}`;

        const occPct = Math.min(100, Math.max(0, latest.occupancy));
        const progressEl = document.getElementById("passengerProgress");
        progressEl.style.width = `${occPct}%`;
        progressEl.style.background = statusColor(latest.crowd_status);
        const isElevated = latest.crowd_status === "HIGH" || latest.crowd_status === "CRITICAL";
        progressEl.classList.toggle("animated-shimmer", isElevated);

        document.getElementById("occupancy").textContent = `${latest.occupancy.toFixed(1)}%`;
        document.getElementById("occupancyMeta").textContent =
            `Avg ${summary.avg_occupancy.toFixed(1)}% \u2022 Peak ${summary.peak_occupancy.toFixed(1)}%`;

        const statusEl = document.getElementById("status");
        statusEl.textContent = latest.crowd_status;
        statusEl.className = `status-badge ${latest.crowd_status.toLowerCase()}`;

        document.getElementById("lastUpdated").textContent = formatTime(latest.timestamp);

        const ts = new Date(latest.timestamp.replace(" ", "T") + "Z");
        const ageSec = (Date.now() - ts.getTime()) / 1000;
        const isOnline = ageSec >= 0 && ageSec <= 15;

        camera.textContent = isOnline ? "ONLINE" : "STALE / OFFLINE";
        camera.className = `status-text ${isOnline ? "online" : "offline"}`;
        cameraDot.classList.toggle("online", isOnline);

        updateAlertBanner(latest);
        renderTable(data);
        renderCharts(data);
    } catch (err) {
        camera.textContent = "CONNECTION ERROR";
        camera.className = "status-text offline";
        cameraDot.classList.remove("online");
        console.error("Dashboard refresh error:", err);
    }
}

// Event listeners
coachFilter.addEventListener("change", refreshDashboard);
limitFilter.addEventListener("change", refreshDashboard);
statusFilter.addEventListener("change", () => {
    visibleRecordLimit = 5;
    renderTable(latestRecords);
});

viewMoreRecordsBtn.addEventListener("click", () => {
    const filterStatus = statusFilter.value;
    const filteredCount = filterStatus === "ALL"
        ? latestRecords.length
        : latestRecords.filter(r => (r.crowd_status || "").toUpperCase() === filterStatus).length;

    if (visibleRecordLimit < filteredCount) {
        visibleRecordLimit += 10;
    } else {
        visibleRecordLimit = 5;
    }
    renderTable(latestRecords);
});

document.querySelectorAll(".nav-tab").forEach(tab => {
    tab.addEventListener("click", () => {
        const target = tab.dataset.target;
        document.querySelectorAll(".nav-tab").forEach(t => t.classList.remove("active"));
        tab.classList.add("active");
        document.querySelectorAll(".tab-panel").forEach(panel => {
            panel.classList.toggle("active", panel.dataset.tab === target);
        });
        if (target === "stats" && crowdChart) {
            crowdChart.resize();
        }
    });
});

window.addEventListener("resize", () => {
    if (crowdChart) {
        crowdChart.resize();
    }
});

document.querySelectorAll(".pos-btn").forEach(btn => {
    btn.addEventListener("click", () => {
        document.querySelectorAll(".pos-btn").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        selectedPlatformPosition = Number(btn.dataset.pos) || 1;
        if (fromStationSelect && toStationSelect) {
            fromStationSelect.addEventListener("change", updateJourneyPlan);
            toStationSelect.addEventListener("change", updateJourneyPlan);
        }

        if (swapStationsBtn && fromStationSelect && toStationSelect) {
            swapStationsBtn.addEventListener("click", () => {
                const tmp = fromStationSelect.value;
                fromStationSelect.value = toStationSelect.value;
                toStationSelect.value = tmp;
                updateJourneyPlan();
            });
        }

        const checkRouteBtn = document.getElementById("checkRouteBtn");
        if (checkRouteBtn) {
            checkRouteBtn.addEventListener("click", async () => {
                await Promise.all([updateJourneyPlan(), refreshDashboard()]);
                const trainCard = document.getElementById("trainCard");
                if (trainCard) {
                    trainCard.scrollIntoView({ behavior: "smooth", block: "start" });
                }
            });
        }

        loadStationsAndJourney();
        refreshDashboard();
    });
});

document.querySelectorAll(".seg-btn").forEach(btn => {
    btn.addEventListener("click", () => {
        document.querySelectorAll(".seg-btn").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        chartMetric = btn.dataset.metric;
        renderCharts(latestRecords);
    });
});

refreshToggle.addEventListener("click", () => {
    autoRefreshEnabled = !autoRefreshEnabled;
    refreshToggle.classList.toggle("active", autoRefreshEnabled);
    refreshToggle.setAttribute("aria-pressed", String(autoRefreshEnabled));
    refreshToggle.textContent = autoRefreshEnabled ? "Live: 5s" : "Paused";
    if (autoRefreshEnabled) if (fromStationSelect && toStationSelect) {
        fromStationSelect.addEventListener("change", updateJourneyPlan);
        toStationSelect.addEventListener("change", updateJourneyPlan);
    }

    if (swapStationsBtn && fromStationSelect && toStationSelect) {
        swapStationsBtn.addEventListener("click", () => {
            const tmp = fromStationSelect.value;
            fromStationSelect.value = toStationSelect.value;
            toStationSelect.value = tmp;
            updateJourneyPlan();
        });
    }

    const checkRouteBtn = document.getElementById("checkRouteBtn");
    if (checkRouteBtn) {
        checkRouteBtn.addEventListener("click", async () => {
            await Promise.all([updateJourneyPlan(), refreshDashboard()]);
            const trainCard = document.getElementById("trainCard");
            if (trainCard) {
                trainCard.scrollIntoView({ behavior: "smooth", block: "start" });
            }
        });
    }

    loadStationsAndJourney();
    refreshDashboard();
});

exportCsvBtn.addEventListener("click", () => {
    const coach = coachFilter.value;
    const limit = limitFilter.value;
    window.location.href = `/api/export?coach_id=${encodeURIComponent(coach)}&limit=${encodeURIComponent(limit)}`;
});

if (fromStationSelect && toStationSelect) {
    fromStationSelect.addEventListener("change", updateJourneyPlan);
    toStationSelect.addEventListener("change", updateJourneyPlan);
}

if (swapStationsBtn && fromStationSelect && toStationSelect) {
    swapStationsBtn.addEventListener("click", () => {
        const tmp = fromStationSelect.value;
        fromStationSelect.value = toStationSelect.value;
        toStationSelect.value = tmp;
        updateJourneyPlan();
    });
}

const checkRouteBtn = document.getElementById("checkRouteBtn");
if (checkRouteBtn) {
    checkRouteBtn.addEventListener("click", async () => {
        await Promise.all([updateJourneyPlan(), refreshDashboard()]);
        const trainCard = document.getElementById("trainCard");
        if (trainCard) {
            trainCard.scrollIntoView({ behavior: "smooth", block: "start" });
        }
    });
}

// Live Demo Simulator Controls
const demoToggleBtn = document.getElementById("demoToggleBtn");
const demoBar = document.getElementById("demoBar");
const demoStatusMsg = document.getElementById("demoStatusMsg");
const autoDemoBtn = document.getElementById("autoDemoBtn");
const stepDemoBtn = document.getElementById("stepDemoBtn");
const rushDemoBtn = document.getElementById("rushDemoBtn");
const resetDemoBtn = document.getElementById("resetDemoBtn");
let autoDemoTimer = null;

async function runDemoStep(mode) {
    if (demoStatusMsg) {
        demoStatusMsg.textContent = `Running ${mode.replace("_", " ")} step...`;
    }
    try {
        const res = await fetch("/api/demo/step", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ mode })
        });
        if (!res.ok) throw new Error("Demo request failed");
        const data = await res.json();
        if (demoStatusMsg && data.train_event) {
            demoStatusMsg.textContent = data.train_event;
        }
        await Promise.all([updateJourneyPlan(), refreshDashboard()]);
    } catch (err) {
        if (demoStatusMsg) {
            demoStatusMsg.textContent = "Demo step failed. Check server connection.";
        }
        console.error(err);
    }
}

if (demoToggleBtn && demoBar) {
    demoToggleBtn.addEventListener("click", () => {
        const isOpen = !demoBar.classList.toggle("hidden");
        demoToggleBtn.classList.toggle("active", isOpen);
        demoToggleBtn.setAttribute("aria-pressed", String(isOpen));
    });
}

if (autoDemoBtn) {
    autoDemoBtn.addEventListener("click", () => {
        if (autoDemoTimer) {
            clearInterval(autoDemoTimer);
            autoDemoTimer = null;
            autoDemoBtn.classList.remove("active");
            autoDemoBtn.textContent = "\u25B6 Auto Demo";
            if (demoStatusMsg) demoStatusMsg.textContent = "Auto Demo paused.";
        } else {
            autoDemoBtn.classList.add("active");
            autoDemoBtn.textContent = "\u23F8 Stop Auto";
            runDemoStep("normal");
            autoDemoTimer = setInterval(() => runDemoStep("normal"), 3000);
        }
    });
}

if (stepDemoBtn) stepDemoBtn.addEventListener("click", () => runDemoStep("normal"));
if (rushDemoBtn) rushDemoBtn.addEventListener("click", () => runDemoStep("rush_hour"));
if (resetDemoBtn) {
    resetDemoBtn.addEventListener("click", () => {
        if (autoDemoTimer) {
            clearInterval(autoDemoTimer);
            autoDemoTimer = null;
            if (autoDemoBtn) {
                autoDemoBtn.classList.remove("active");
                autoDemoBtn.textContent = "\u25B6 Auto Demo";
            }
        }
        runDemoStep("reset");
    });
}

// Metro Network Map Zoom Controls
const metroMapImg = document.getElementById("metroMapImg");
const mapZoomIn = document.getElementById("mapZoomIn");
const mapZoomOut = document.getElementById("mapZoomOut");
const mapZoomReset = document.getElementById("mapZoomReset");
let mapZoomPct = 100;

function applyMapZoom() {
    if (!metroMapImg) return;
    metroMapImg.style.width = `${mapZoomPct}%`;
    if (mapZoomReset) mapZoomReset.textContent = `${mapZoomPct}%`;
}

if (mapZoomIn) {
    mapZoomIn.addEventListener("click", () => {
        mapZoomPct = Math.min(260, mapZoomPct + 30);
        applyMapZoom();
    });
}
if (mapZoomOut) {
    mapZoomOut.addEventListener("click", () => {
        mapZoomPct = Math.max(100, mapZoomPct - 30);
        applyMapZoom();
    });
}
if (mapZoomReset) {
    mapZoomReset.addEventListener("click", () => {
        mapZoomPct = 100;
        applyMapZoom();
    });
}

loadStationsAndJourney();
refreshDashboard();
setInterval(() => {
    if (autoRefreshEnabled) {
        if (fromStationSelect && toStationSelect) {
            fromStationSelect.addEventListener("change", updateJourneyPlan);
            toStationSelect.addEventListener("change", updateJourneyPlan);
        }

        if (swapStationsBtn && fromStationSelect && toStationSelect) {
            swapStationsBtn.addEventListener("click", () => {
                const tmp = fromStationSelect.value;
                fromStationSelect.value = toStationSelect.value;
                toStationSelect.value = tmp;
                updateJourneyPlan();
            });
        }

        const checkRouteBtn = document.getElementById("checkRouteBtn");
        if (checkRouteBtn) {
            checkRouteBtn.addEventListener("click", async () => {
                await Promise.all([updateJourneyPlan(), refreshDashboard()]);
                const trainCard = document.getElementById("trainCard");
                if (trainCard) {
                    trainCard.scrollIntoView({ behavior: "smooth", block: "start" });
                }
            });
        }

        loadStationsAndJourney();
        refreshDashboard();
    }
}, 5000);

// Live-reload watcher: reloads browser automatically when HTML, CSS, JS, or app.py changes
let currentDevVersion = null;
async function checkDevReload() {
    try {
        const res = await fetch("/api/dev/version", { cache: "no-store" });
        if (!res.ok) return;
        const { version } = await res.json();
        if (currentDevVersion === null) {
            currentDevVersion = version;
        } else if (version !== currentDevVersion) {
            window.location.reload();
        }
    } catch {
        // Server may be restarting after an app.py edit; retry on next tick
    }
}
checkDevReload();
setInterval(checkDevReload, 800);
