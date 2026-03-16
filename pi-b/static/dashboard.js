let chart;

function loadDashboard() {

  // ===== Parking Status =====
  fetch("/api/parking_status")
    .then(res => res.json())
    .then(data => {
        document.getElementById("memberCount").innerText = data.member;
        document.getElementById("guestCount").innerText = data.guest;

        // 🔥 เพิ่ม Available (ถ้ามี element)
        if(document.getElementById("memberAvailable")){
            document.getElementById("memberAvailable").innerText = data.member_available;
        }
        if(document.getElementById("guestAvailable")){
            document.getElementById("guestAvailable").innerText = data.guest_available;
        }
        // 🔥 ตรงนี้เพิ่มเพื่อให้ FULL แสดง
        const guestCard = document.getElementById("guestCard");

        if(data.guest_available <= 0){
            guestCard.classList.add("full");
            document.getElementById("guestAvailable").innerText = "FULL";
        } else {
            guestCard.classList.remove("full");
        }


    });

  fetch("/api/logs")
    .then(res => res.json())
    .then(data => {

      // Summary
      document.getElementById("total").innerText = data.total;
      document.getElementById("allowed").innerText = data.allowed;
      document.getElementById("denied").innerText = data.denied;

      // Table
      const table = document.getElementById("log-table");
      table.innerHTML = "";

      data.logs.forEach(log => {
        const row = `
          <tr>
            <td>${log.name}</td>
            <td>${log.plate}</td>
            <td>${log.time}</td>
            <td class="${log.status === 'Allowed' ? 'ok' : 'bad'}">
              ${log.status}
            </td>
            <td>${log.channel}</td>
            <td>
              ${log.status === 'Allowed'
                ? `<button class="exit-btn" onclick="exitCar('${log.plate}')">Exit</button>`
                : '-'}
            </td>
          </tr>`;
        table.innerHTML += row;
      });

      // Latest plate
      if (data.logs.length > 0) {
        const last = data.logs[0];
        document.getElementById("lastPlate").innerText = last.plate;
        document.getElementById("lastStatus").innerText = last.status;

        if (last.image_path) {
          document.getElementById("lastImage").src =
            "/static/" + last.image_path + "?t=" + new Date().getTime();
        }
      }
    });
}

setInterval(loadDashboard, 3000);
loadDashboard();



function loadByDate() {
  const date = document.getElementById("selectDate").value;
  if (!date) return;

  fetch(`/api/activity?date=${date}`)
    .then(res => res.json())
    .then(data => {
      const ctx = document.getElementById("activityChart");

      if (chart) chart.destroy();

      chart = new Chart(ctx, {
        type: "bar",
        data: {
          labels: data.labels,
          datasets: [
            { label: "Allowed", data: data.allowed, backgroundColor: "green" },
            { label: "Denied", data: data.denied, backgroundColor: "red" }
          ]
        },
        options: {
          responsive: true,
          scales: { y: { beginAtZero: true } }
        }
      });
    });
}


function loadChart() {
  fetch("/api/activity")
    .then(res => res.json())
    .then(data => {
      const ctx = document.getElementById("activityChart");

      if (chart) chart.destroy();

      chart = new Chart(ctx, {
        type: "bar",
        data: {
          labels: data.labels,
          datasets: [
            {
              label: "Allowed",
              data: data.allowed,
              backgroundColor: "green"
            },
            {
              label: "Denied",
              data: data.denied,
              backgroundColor: "red"
            }
          ]
        },
        options: {
          responsive: true,
          scales: { y: { beginAtZero: true } }
        }
      });
    });
}

setInterval(loadChart, 5000);
loadChart();


function simulateExit(){
    const plate = document.getElementById("exitPlate").value;

    fetch("/api/exit",{
        method:"POST",
        headers:{"Content-Type":"application/json"},
        body:JSON.stringify({plate_no:plate})
    })
    .then(res=>res.json())
    .then(data=>{
        alert("Exited: "+data.plate);
        loadDashboard();
    });
}


function exitCar(plate){
    fetch('/api/exit',{
        method:'POST',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({plate_no: plate})
    })
    .then(res=>res.json())
    .then(data=>{
        loadDashboard();   // 🔥 แก้จาก loadLogs/loadParkingStatus
    });
}

function loadAnalytics(){
    fetch('/api/analytics')
    .then(res=>res.json())
    .then(data=>{
        if(!data.peak_hour) return;

        document.getElementById("peakHour").innerText = data.peak_hour + ":00";
        document.getElementById("avgHour").innerText = data.average_per_hour;
        document.getElementById("predictHour").innerText = data.prediction_next_hour;
        document.getElementById("memberRatio").innerText = data.member_ratio + "%";
        document.getElementById("guestRatio").innerText = data.guest_ratio + "%";
        document.getElementById("avgDuration").innerText = data.average_duration + " hrs";

        // Heatmap
        const heatmap = document.getElementById("heatmap");
        heatmap.innerHTML = "";

        Object.keys(data.heatmap).forEach(hour=>{
            const value = data.heatmap[hour];
            const intensity = Math.min(value*20,255);
            const color = `rgb(0, ${intensity}, 0)`;

            heatmap.innerHTML +=
              `<div title="${hour}:00 = ${value} cars"
                    style="background:${color}"></div>`;
        });
    });
}

setInterval(loadAnalytics,5000);
loadAnalytics();