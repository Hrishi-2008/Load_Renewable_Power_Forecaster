console.log("Js File is successfully linked.");

let date1,date2;
let Countryselected = false;
let Dateselected = false;

let DateInput = document.getElementById("Dateoption");
const initialDates = JSON.parse(DateInput.dataset.bsSelectedDates || "[]");
if (initialDates.length >= 2) {
  date1 = initialDates[0];
  date2 = initialDates.at(-1);
  Dateselected = true;
}

DateInput.addEventListener("change.bs.datepicker",(event) => {
    const allDates = event.dates;
    if(allDates.length >= 2){
        date1 = allDates[0];
        date2 = allDates.at(-1);
        Dateselected = true;
    }else{
        Dateselected = false;
    }
});

let CountryInput = document.getElementById("Country");
CountryInput.addEventListener("change",(event) => {
    if(event.currentTarget.value!=""){
        Countryselected = true;
    }else{
        Countryselected = false;
    }
});

function check(){
    let alert = document.getElementById("AlertMsg");
    alert.innerHTML = "";
    if(!Countryselected && !Dateselected){
        let msg = document.createElement("p");
        msg.textContent = "Select a Country and Input and Final Dates.";
        alert.append(msg);
        alert.classList.remove("d-none");
        return false;
    }else if(!Countryselected){
        let msg = document.createElement("p");
        msg.textContent = "Select a Country.";
        alert.append(msg);
        alert.classList.remove("d-none");
        return false;
    }else if(!Dateselected){
        let msg = document.createElement("p");
        msg.textContent = "Select Input and Final Dates.";
        alert.append(msg);
        alert.classList.remove("d-none");
        return false;
    }else{
        alert.innerHTML = "";
        alert.classList.add("d-none");
        return true;
    }
}


// Configuring Chart Options (Done with AI)
const chartOptions = {
    responsive: true,
    maintainAspectRatio: false,

    scales: {
        x: {
            ticks: {
                autoSkip: true,
                maxTicksLimit: 7,
                maxRotation: 0,
                minRotation: 0,

                callback: function(value) {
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
document.getElementById("PredictBtn").addEventListener("click",GetPredictions);
async function GetPredictions(){

    if(!check()){
        console.log("Alert Sent Successfully.");
        return;
    }

    document.getElementById("ChartsSection").classList.remove("d-none");
    ["Load_Chart", "Wind_Chart", "Solar_Chart"].forEach((id) => {
        const existingChart = Chart.getChart(id);
        if (existingChart) existingChart.destroy();
    });

    // const country = document.getElementById("Country").value;
    // const date1 = document.getElementById("date1").value;
    // const date2 = document.getElementById("date2").value;

    let country = CountryInput.value;

    // const url = `http://127.0.0.1:8000/predict`+`?country=${country}`+`&date1=${date1}`+`&date2=${date2}`;

    const url = `https://fluxtrend-backend-service.onrender.com/predict`+`?country=${country}`+`&date1=${date1}`+`&date2=${date2}`;

    const response = await fetch(url);
    const result = await response.json();
    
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
}


