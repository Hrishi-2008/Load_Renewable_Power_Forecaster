console.log("Js File is successfully linked.");

const initial = document.getElementById("date1");
const final = document.getElementById("date2");

initial.addEventListener('change', () => {
    final.min = initial.value;
    if(final.value && final.value < initial.value){
        final.value = initial.value;
    }
})


document.getElementById("PredictBtn").addEventListener("click",GetPredictions);

async function GetPredictions(){
    const country = document.getElementById("Country").value;
    const date1 = document.getElementById("date1").value;
    const date2 = document.getElementById("date2").value;

    const url = `http://127.0.0.1:8000/predict`+`?country=${country}`+`&date1=${date1}`+`&date2=${date2}`;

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
        }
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
        }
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
        }
    });
}


