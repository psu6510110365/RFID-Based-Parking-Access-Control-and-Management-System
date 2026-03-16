let chart;

async function loadData() {
  const res = await fetch("/api/logs");
  const data = await res.json();

  document.getElementById("total").innerText = data.total;
  document.getElementById("allowed").innerText = data.allowed;
  document.getElementById("denied").innerText = data.denied;

  const tbody = document.getElementById("logs");
  tbody.innerHTML = "";

  data.logs.forEach(l => {
    tbody.innerHTML += `
      <tr>
        <td>${l.name}</td>
        <td>${l.plate}</td>
        <td>${l.time}</td>
        <td class="${l.status.toLowerCase()}">${l.status}</td>
        <td>${l.channel}</td>
      </tr>
    `;
  });

  updateChart(data.allowed, data.denied);
}

function updateChart(allowed, denied) {
  if (!chart) {
    const ctx = document.getElementById("chart").getContext("2d");
    chart = new Chart(ctx, {
      type: "doughnut",
      data: {
        labels: ["Allowed", "Denied"],
        datasets: [{
          data: [allowed, denied],
          backgroundColor: ["#4CAF50", "#F44336"]
        }]
      }
    });
  } else {
    chart.data.datasets[0].data = [allowed, denied];
    chart.update();
  }
}

setInterval(loadData, 3000);
loadData();