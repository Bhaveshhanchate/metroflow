const themeToggle = document.getElementById("themeToggle");

function updateTheme() {
    const isLight = document.body.classList.contains("light");

    themeToggle.querySelector(".toggle-label").textContent =
        isLight ? "LIGHT" : "DARK";

    themeToggle.querySelector(".toggle-circle").textContent =
        isLight ? "\u2600" : "\u263E";

    themeToggle.setAttribute("aria-pressed", String(isLight));

    localStorage.setItem("theme", isLight ? "light" : "dark");
}

if (localStorage.getItem("theme") === "light") {
    document.body.classList.add("light");
}

themeToggle.onclick = () => {
    document.body.classList.toggle("light");
    updateTheme();
};

updateTheme();

function formatTime(timestamp) {
    return new Date(timestamp.replace(" ", "T") + "Z")
        .toLocaleString("en-IN", {
            timeZone: "Asia/Kolkata"
        });
}

async function loadDashboard() {
    const camera = document.getElementById("cameraStatus");

    try {
        const response = await fetch("/api/crowd", {
            cache: "no-store"
        });

        if (!response.ok) {
            throw new Error("API unavailable");
        }

        const data = await response.json();

        if (data.length === 0) {
            camera.textContent = "No Data";
            camera.className = "offline";
            return;
        }

        const latest = data[0];

        document.getElementById("coach").textContent =
            latest.coach_id;

        document.getElementById("passengers").textContent =
            latest.passenger_count + "/" + latest.capacity;

        document.getElementById("occupancy").textContent =
            latest.occupancy.toFixed(1) + "%";

        const status = document.getElementById("status");
        status.textContent = latest.crowd_status;
        status.className = latest.crowd_status.toLowerCase();

        document.getElementById("lastUpdated").textContent =
            formatTime(latest.timestamp);

        const timestamp = new Date(
            latest.timestamp.replace(" ", "T") + "Z"
        );

        const age = (Date.now() - timestamp.getTime()) / 1000;

        camera.textContent = age >= 0 && age <= 15
            ? "ONLINE"
            : "OFFLINE / STALE DATA";

        camera.className = age >= 0 && age <= 15
            ? "online"
            : "offline";

        const records = document.getElementById("records");
        records.replaceChildren();

        data.forEach(item => {
            const row = records.insertRow();

            const values = [
                item.coach_id,
                item.passenger_count,
                item.capacity,
                item.occupancy.toFixed(1) + "%",
                item.crowd_status,
                formatTime(item.timestamp)
            ];

            values.forEach((value, index) => {
                const cell = row.insertCell();
                cell.textContent = value;

                if (index === 4) {
                    cell.className = item.crowd_status.toLowerCase();
                }
            });
        });

    } catch (error) {
        camera.textContent = "CONNECTION ERROR";
        camera.className = "offline";
        console.error(error);
    }
}

loadDashboard();
setInterval(loadDashboard, 5000);


let crowdChart;

async function updateChart() {
    try {
        const response = await fetch("/api/crowd", {cache: "no-store"});
        const data = await response.json();
        const records = [...data].reverse();

        const labels = records.map(item =>
            new Date(item.timestamp.replace(" ", "T") + "Z")
            .toLocaleTimeString("en-IN", {
                timeZone: "Asia/Kolkata"
            })
        );

        const counts = records.map(item => item.passenger_count);
        const isLight = document.body.classList.contains("light");
        const textColor = isLight ? "#334155" : "#94a3b8";
        const gridColor = isLight ? "#e2e8f0" : "#334155";

        if (!crowdChart) {
            crowdChart = new Chart(document.getElementById("crowdChart"), {
                type: "line",
                data: {
                    labels: labels,
                    datasets: [{
                        label: "Passenger Count",
                        data: counts,
                        borderColor: "#38bdf8",
                        backgroundColor: "rgba(56,189,248,0.15)",
                        fill: true,
                        tension: 0.4,
                        pointRadius: 4,
                        borderWidth: 3
                    }]
                },
                options: {
                    responsive: true,
                    scales: {
                        y: {
                            beginAtZero: true,
                            suggestedMax: 20,
                            ticks: {color: textColor, precision: 0},
                            grid: {color: gridColor}
                        },
                        x: {
                            ticks: {color: textColor},
                            grid: {color: gridColor}
                        }
                    },
                    plugins: {
                        legend: {
                            labels: {color: textColor}
                        }
                    }
                }
            });
        } else {
            crowdChart.data.labels = labels;
            crowdChart.data.datasets[0].data = counts;
            crowdChart.options.scales.x.ticks.color = textColor;
            crowdChart.options.scales.y.ticks.color = textColor;
            crowdChart.options.scales.x.grid.color = gridColor;
            crowdChart.options.scales.y.grid.color = gridColor;
            crowdChart.options.plugins.legend.labels.color = textColor;
            crowdChart.update("none");
        }
    } catch (error) {
        console.error("Chart Error:", error);
    }
}

updateChart();
setInterval(updateChart, 5000);

document.getElementById("themeToggle")
    .addEventListener("click", updateChart);

