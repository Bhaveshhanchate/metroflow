const themeToggle = document.getElementById("themeToggle");
const soundToggle = document.getElementById("soundToggle");
const soundIcon = document.getElementById("soundIcon");
const coachFilter = document.getElementById("coachFilter");
const limitFilter = document.getElementById("limitFilter");
const statusFilter = document.getElementById("statusFilter");
const refreshToggle = document.getElementById("refreshToggle");
const exportCsvBtn = document.getElementById("exportCsvBtn");
const alertBanner = document.getElementById("alertBanner");
const dismissAlertBtn = document.getElementById("dismissAlert");
const viewMoreRecordsBtn = document.getElementById("viewMoreRecordsBtn");

let chartMetric = "passengers";
let autoRefreshEnabled = true;
let soundEnabled = false;
let alertDismissedForId = null;
let lastAlertedId = null;
let visibleRecordLimit = 5;
let latestRecords = [];
let crowdChart = null;

// Theme: white/light is default; body.dark enables dark mode
function updateTheme() {
    const isDark = document.body.classList.contains("dark");
    themeToggle.querySelector(".toggle-label").textContent = isDark ? "DARK" : "LIGHT";
    themeToggle.querySelector(".toggle-circle").textContent = isDark ? "\u263E" : "\u2600";
    themeToggle.setAttribute("aria-pressed", String(isDark));
    localStorage.setItem("theme", isDark ? "dark" : "light");
}

if (localStorage.getItem("theme") === "dark") {
    document.body.classList.add("dark");
}
updateTheme();

    themeToggle.addEventListener("click", () => {
    document.body.classList.toggle("dark");
    updateTheme();
    renderCharts(latestRecords);
});

// Sound alert using Web Audio API (no external audio file needed)
function playCriticalChime() {
    if (!soundEnabled) return;
    try {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (!AudioCtx) return;
        const ctx = new AudioCtx();
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = "sine";
        osc.frequency.setValueAtTime(880, ctx.currentTime);
        osc.frequency.setValueAtTime(660, ctx.currentTime + 0.14);
        gain.gain.setValueAtTime(0.08, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.35);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start();
        osc.stop(ctx.currentTime + 0.35);
    } catch (e) {
        console.warn("Audio alert unavailable:", e);
    }
}

soundToggle.addEventListener("click", () => {
    soundEnabled = !soundEnabled;
    soundToggle.classList.toggle("active", soundEnabled);
    soundToggle.setAttribute("aria-pressed", String(soundEnabled));
    soundIcon.textContent = soundEnabled ? "\uD83D\uDD14" : "\uD83D\uDD15";
    soundToggle.querySelector(".btn-label").textContent = soundEnabled ? "Alerts On" : "Alerts Off";
});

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

        if (st === "CRITICAL" && lastAlertedId !== latest.id) {
            lastAlertedId = latest.id;
            playCriticalChime();
        }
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
    const isDark = document.body.classList.contains("dark");
    const textColor = isDark ? "#a1a1aa" : "#475569";
    const gridColor = isDark ? "#262626" : "#e2e8f0";
    const lineColor = isDark ? "#38bdf8" : "#0284c7";
    const fillColor = isDark ? "rgba(56, 189, 248, 0.16)" : "rgba(2, 132, 199, 0.12)";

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

function renderSuggestedCoach(suggested) {
    const titleEl = document.getElementById("suggestedCoachTitle");
    const statusEl = document.getElementById("suggestedCoachStatus");
    const metaEl = document.getElementById("suggestedCoachMeta");
    const progressEl = document.getElementById("suggestedCoachProgress");
    if (!titleEl || !statusEl || !metaEl || !progressEl) return;

    if (!suggested) {
        titleEl.textContent = "No Coach Available";
        statusEl.textContent = "NO DATA";
        statusEl.className = "pill no-data";
        metaEl.textContent = "Waiting for coach telemetry...";
        progressEl.style.width = "0%";
        progressEl.style.background = "var(--border)";
        return;
    }

    titleEl.textContent = `Coach ${suggested.coach_id}`;
    const stLower = (suggested.crowd_status || "").toLowerCase();
    statusEl.textContent = suggested.crowd_status;
    statusEl.className = `pill ${stLower}`;
    metaEl.textContent = `${suggested.passenger_count}/${suggested.capacity} passengers \u2022 ${suggested.occupancy.toFixed(1)}% occupancy \u2022 Lowest crowd`;
    const occVal = Math.min(100, Math.max(0, suggested.occupancy));
    progressEl.style.width = `${occVal}%`;
    progressEl.style.background = statusColor(suggested.crowd_status);
}

function renderCoachCards(coachesDetail, suggestedCoachId) {
    const grid = document.getElementById("coachGrid");
    if (!grid || !Array.isArray(coachesDetail)) return;
    grid.replaceChildren();

    const selectedCoach = coachFilter.value;

    coachesDetail.forEach(item => {
        const tile = document.createElement("button");
        tile.type = "button";
        tile.className = `coach-tile${selectedCoach === item.coach_id ? " active" : ""}`;
        tile.addEventListener("click", () => {
            coachFilter.value = coachFilter.value === item.coach_id ? "ALL" : item.coach_id;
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

        tile.appendChild(top);
        tile.appendChild(metrics);
        tile.appendChild(track);
        grid.appendChild(tile);
    });
}

async function refreshDashboard() {
    const camera = document.getElementById("cameraStatus");
    const cameraDot = document.getElementById("cameraDot");
    const coach = coachFilter.value;
    const limit = limitFilter.value;
    const qs = `coach_id=${encodeURIComponent(coach)}&limit=${encodeURIComponent(limit)}`;

    try {
        const [crowdRes, summaryRes] = await Promise.all([
            fetch(`/api/crowd?${qs}`, { cache: "no-store" }),
            fetch(`/api/summary?${qs}`, { cache: "no-store" })
        ]);

        if (!crowdRes.ok || !summaryRes.ok) {
            throw new Error("API unavailable");
        }

        const data = await crowdRes.json();
        const summary = await summaryRes.json();

        latestRecords = data;
        updateCoachOptions(summary.coaches);
        renderSuggestedCoach(summary.suggested_coach);
        renderCoachCards(summary.coaches_detail, summary.suggested_coach ? summary.suggested_coach.coach_id : null);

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
    if (autoRefreshEnabled) refreshDashboard();
});

exportCsvBtn.addEventListener("click", () => {
    const coach = coachFilter.value;
    const limit = limitFilter.value;
    window.location.href = `/api/export?coach_id=${encodeURIComponent(coach)}&limit=${encodeURIComponent(limit)}`;
});

refreshDashboard();
setInterval(() => {
    if (autoRefreshEnabled) {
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
