console.log("Js File is successfully linked.");

let date1, date2;
let Countryselected = false;
let Dateselected = false;

let DateInput = document.getElementById("Dateoption");
const initialDates = JSON.parse(DateInput.dataset.bsSelectedDates || "[]");
if (initialDates.length >= 2) {
    date1 = initialDates[0];
    date2 = initialDates.at(-1);
    Dateselected = true;
}

DateInput.addEventListener("change.bs.datepicker", (event) => {
    const allDates = event.dates;
    if (allDates.length >= 2) {
        date1 = allDates[0];
        date2 = allDates.at(-1);
        Dateselected = true;
    } else {
        Dateselected = false;
    }
});


let AlertIcon = document.createElement("img");
AlertIcon.src = "Alert.svg";
AlertIcon.alt = "Alert";

function check() {
    let alert = document.getElementById("AlertMsg");
    alert.innerHTML = "";
    if (!Countryselected && !Dateselected) {
        let msg = document.createElement("p");
        msg.textContent = "Select a Country and Input and Final Dates.";
        alert.append(AlertIcon);
        alert.append(msg);
        alert.classList.remove("d-none");
        return false;
    } else if (!Countryselected) {
        let msg = document.createElement("p");
        msg.textContent = "Select a Country.";
        alert.append(AlertIcon);
        alert.append(msg);
        alert.classList.remove("d-none");
        return false;
    } else if (!Dateselected) {
        let msg = document.createElement("p");
        msg.textContent = "Select Input and Final Dates.";
        alert.append(AlertIcon);
        alert.append(msg);
        alert.classList.remove("d-none");
        return false;
    } else {
        alert.innerHTML = "";
        alert.classList.add("d-none");
        return true;
    }
}

const ChartSection = document.getElementById("ChartsSection").innerHTML;

let spinner = document.createElement("div");
spinner.classList.add("spinner-border");
spinner.style.width = "3rem";
spinner.style.height = "3rem";
spinner.role = "status";

let spinner_span = document.createElement("span");
spinner_span.classList.add("visually-hidden");
spinner_span.textContent = "Loading";

spinner.appendChild(spinner_span);


let Result = document.getElementById("Result");

let NavLinks = document.querySelectorAll('button[class="nav-link"]');
NavLinks.forEach(button => {
    button.addEventListener("click",(event) => {
        let TargetNavLink = document.querySelector(".nav-link.active");
        TargetNavLink.classList.remove("active");
        if(TargetNavLink){
            let TargetSelector = TargetNavLink.getAttribute('data-bs-target');
            if(TargetSelector){
                let TargetElement = document.querySelector(TargetSelector);
                if(TargetElement){
                    TargetElement.classList.remove("active","show");
                }
            }
        }
        let curr_button = event.currentTarget;
        curr_button.classList.add("active");
        TargetSelector = curr_button.getAttribute('data-bs-target');
        if(TargetSelector){
            let TargetElement = document.querySelector(TargetSelector);
            if(TargetElement){
                TargetElement.classList.add("active","show");
            }
        }
    });
});


// Configuring Chart Options (Done with AI)
const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,

    scales: {
        x: {
            afterBuildTicks: function (axis) {
                const labels = axis.chart.data.labels;
                const seenDates = new Set();

                axis.ticks = axis.ticks.filter(tick => {
                    const label = labels[Number(tick.value)];

                    if (!label) return false;

                    const dateKey = new Date(label)
                        .toISOString()
                        .slice(0, 10);

                    if (seenDates.has(dateKey)) {
                        return false;
                    }

                    seenDates.add(dateKey);
                    return true;
                });
            },

            ticks: {
                autoSkip: false,
                maxRotation: 0,
                minRotation: 0,

                callback: function (value) {
                    const date = new Date(
                        this.getLabelForValue(value)
                    );

                    return date.toLocaleDateString("en-GB", {
                        day: "2-digit",
                        month: "short"
                    });
                }
            },

            title: {
                display: true,
                text: "Date"
            }
        }
    }
};


// Displaying the Prediction as Charts. (Partially Done with AI)

let PredictBtn = document.getElementById("PredictBtn");
document.getElementById("PredictBtn").addEventListener("click", GetPredictions);
async function GetPredictions() {

    if (!check()) {
        console.log("Alert Sent Successfully.");
        return;
    }

    let section = document.getElementById("ChartsSection");
    section.innerHTML = ChartSection;

    Result.classList.remove("d-none");
    requestAnimationFrame(() => {
        document.getElementById("NavBar").scrollIntoView({ 
            behavior: 'smooth', 
            block: 'start' 
        });
    });

    let cardBodies = document.querySelectorAll('div[class="card-body"]');
    cardBodies.forEach(body => {
        body.appendChild(spinner.cloneNode(true));
    });

    cardBodies.forEach(cardBody => {
        cardBody.classList.add("d-flex", "align-items-center", "justify-content-center");
    });

    ["Load_Chart", "Wind_Chart", "Solar_Chart"].forEach((id) => {
        const existingChart = Chart.getChart(id);
        if (existingChart) existingChart.destroy();
    });

    let country = selectedCountry;

    // const url = `http://127.0.0.1:8000/predict`+`?country=${country}`+`&date1=${date1}`+`&date2=${date2}`;

    const url = `https://fluxtrend-backend-service.onrender.com/predict` + `?country=${country}` + `&date1=${date1}` + `&date2=${date2}`;

    let result;
    let charts_ids = ["Load_Chart", "Wind_Chart", "Solar_Chart"];
    try {
        const response = await fetch(url);
        result = await response.json();
    } finally {
        let i = 0;
        document.querySelectorAll(".card-body .spinner-border")
            .forEach(s => s.remove());
        cardBodies.forEach(cardBody => {
            cardBody.classList.remove("d-flex", "align-items-center", "justify-content-center");
            let container = document.createElement("div");
            container.classList.add("chart-container");
            let chart = document.createElement("canvas");
            chart.id = charts_ids[i];
            i++;
            container.appendChild(chart);
            cardBody.appendChild(container);
        });
    }

    console.log(result);

    const data = result.data;

    const dates = data.map(row => row.datetime);

    const predictedLoad = data.map(row => row.predicted_load);
    const actualLoad = data.map(row => row.actual_load);

    const predictedWind = data.map(row => row.predicted_wind);
    const actualWind = data.map(row => row.actual_wind);

    const predictedSolar = data.map(row => row.predicted_solar);
    const actualSolar = data.map(row => row.actual_solar);

    new Chart(document.getElementById("Load_Chart"), {
        type: "line",
        data: {
            labels: dates,
            datasets: [
                {
                    label: "Actual Load",
                    data: actualLoad
                },
                {
                    label: "Predicted Load",
                    data: predictedLoad
                }
            ]
        },
        options: chartOptions
    });

    new Chart(document.getElementById("Wind_Chart"), {
        type: "line",
        data: {
            labels: dates,
            datasets: [

                {
                    label: "Actual Wind",
                    data: actualWind
                },
                {
                    label: "Predicted Wind",
                    data: predictedWind
                }
            ]
        },
        options: chartOptions
    });

    new Chart(document.getElementById("Solar_Chart"), {
        type: "line",
        data: {
            labels: dates,
            datasets: [
                {
                    label: "Actual Solar",
                    data: actualSolar
                },
                {
                    label: "Predicted Solar",
                    data: predictedSolar
                }
            ]
        },
        options: chartOptions
    });

    requestAnimationFrame(() => {
        document.getElementById("NavBar").scrollIntoView({ 
            behavior: 'smooth', 
            block: 'start' 
        });
    });

    GetReport();
}




// ------------------------------------
// Interactive Europe Country Map  (Done with AI)
// ------------------------------------

let selectedCountry = "";
const europeMap = L.map("EuropeMap").setView([52, 10], 5);


// Map GeoJSON country names to your dropdown values
const countryCodeByName = {
    "Austria": "AT",
    "Belgium": "BE",
    "Switzerland": "CH",
    "Czech Republic": "CZ",
    "Czechia": "CZ",
    "Germany": "DE",
    "Denmark": "DK",
    "France": "FR",
    "Luxembourg": "LU",
    "Netherlands": "NL",
    "Norway": "NO",
    "Poland": "PL",
    "Sweden": "SE"
};

let countryLayer;


// Style each country
function countryStyle(feature) {

    const countryName = feature.properties.name;
    const countryCode = countryCodeByName[countryName];

    const isSelected = countryCode === selectedCountry;

    return {
        color: "#667575",
        weight: 1,
        fillColor: isSelected ? "#0784e8" : "#a9dcd6",
        fillOpacity: isSelected ? 0.8 : 0.45
    };
}


// Load country boundaries
fetch("https://raw.githubusercontent.com/johan/world.geo.json/master/countries.geo.json")
    .then(response => {
        if (!response.ok) {
            throw new Error("Unable to load country boundaries.");
        }
        return response.json();
    })
    .then(geoData => {

        countryLayer = L.geoJSON(geoData, {

            style: countryStyle,

            onEachFeature: function (feature, layer) {

                const countryName = feature.properties.name;
                const countryCode = countryCodeByName[countryName];

                // Ignore countries that are not in your dataset
                if (!countryCode) return;

                // Permanently display the country name
                layer.bindTooltip(countryName, {
                    permanent: true,
                    direction: "center",
                    className: "country-label"
                });

                // Place the label at the centre of the country
                layer.openTooltip(layer.getBounds().getCenter());

                // Select country when clicked
                layer.on("click", function () {

                    selectedCountry = countryCode;
                    Countryselected = true;

                    countryLayer.setStyle(countryStyle);

                    console.log("Selected Country:", selectedCountry);
                });

                // Hover effect
                layer.on("mouseover", function () {
                    layer.setStyle({
                        weight: 2,
                        color: "#222"
                    });
                });

                layer.on("mouseout", function () {
                    countryLayer.resetStyle(layer);
                });
            }

        }).addTo(europeMap);

    })
    .catch(error => {
        console.error("Map loading error:", error);
    });



async function GetReport() {

    const reportContainer = document.getElementById("AgentReport");

    reportContainer.innerHTML = `
        <div class="d-flex align-items-center gap-3">
            <div class="spinner-border" role="status"></div>
            <p class="mb-0">AI agents are analysing the forecast...</p>
        </div>
    `;

    const country = selectedCountry;

    const url = `https://fluxtrend-backend-service.onrender.com/getReport`
        + `?country=${encodeURIComponent(country)}`
        + `&date1=${encodeURIComponent(date1)}`
        + `&date2=${encodeURIComponent(date2)}`;

    try {

        const response = await fetch(url);
        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.detail || "Unable to generate report.");
        }

        console.log("Agent Report:", result);

        const finalReport = result.final_report;

        if (!finalReport) {
            throw new Error("The backend did not return a final report.");
        }

        reportContainer.innerHTML = "";

        // Function to create report cards safely
        function createReportCard(title) {

            const card = document.createElement("div");
            card.classList.add("card", "mb-4");

            const body = document.createElement("div");
            body.classList.add("card-body");

            const heading = document.createElement("h4");
            heading.textContent = title;

            body.appendChild(heading);
            card.appendChild(body);

            reportContainer.appendChild(card);

            return body;
        }

        // Executive Summary
        let body = createReportCard("Executive Summary");

        let paragraph = document.createElement("p");
        paragraph.textContent = finalReport.executive_summary || "Not available.";
        body.appendChild(paragraph);

        // Forecasting Performance
        body = createReportCard("Forecasting Performance");

        paragraph = document.createElement("p");
        paragraph.classList.add("report-text");
        paragraph.textContent = finalReport.forecasting_performance || "Not available.";
        body.appendChild(paragraph);

        // Anomaly and Risk Analysis
        body = createReportCard("Anomaly and Risk Analysis");

        paragraph = document.createElement("p");
        paragraph.classList.add("report-text");
        paragraph.textContent = finalReport.anomaly_and_risk_findings || "Not available.";
        body.appendChild(paragraph);

        // Energy Flow Analysis
        body = createReportCard("Energy Flow Analysis");

        paragraph = document.createElement("p");
        paragraph.textContent = finalReport.energy_flow_analysis || "Not available.";
        body.appendChild(paragraph);

        // Recommendations
        body = createReportCard("Recommendations");

        const recommendations = document.createElement("ul");

        (finalReport.recommendations || []).forEach(item => {
            const li = document.createElement("li");
            li.textContent = item;
            recommendations.appendChild(li);
        });

        body.appendChild(recommendations);

        // Limitations
        body = createReportCard("Limitations");

        const limitations = document.createElement("ul");

        (finalReport.limitations || []).forEach(item => {
            const li = document.createElement("li");
            li.textContent = item;
            limitations.appendChild(li);
        });

        body.appendChild(limitations);

    } catch (error) {

        console.error("Report generation error:", error);

        reportContainer.textContent = "";

        const errorMessage = document.createElement("div");
        errorMessage.classList.add("alert", "alert-danger");
        errorMessage.textContent = error.message;

        reportContainer.appendChild(errorMessage);
    }
}
