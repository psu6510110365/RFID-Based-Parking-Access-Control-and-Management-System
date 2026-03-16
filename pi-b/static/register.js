function scanUID() {
  fetch("http://192.168.1.102:6000/rfid/scan")
    .then(res => res.json())
    .then(data => {
      if (data.uid) {
        document.getElementById("uid").value = data.uid;
        document.getElementById("msg").innerText = "RFID scanned: " + data.uid;
      } else {
        alert("No RFID scanned yet");
      }
    })
    .catch(err => {
      console.error(err);
      alert("Cannot connect to RFID device");
    });
}

function registerMember() {
  const name  = document.getElementById("name").value;
  const plate = document.getElementById("plate").value;
  const uid   = document.getElementById("uid").value;

  if (!name || !plate || !uid) {
    alert("Please fill all fields");
    return;
  }

  fetch("/api/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name: name,
      plate_no: plate,
      uid: uid
    })
  })
  .then(res => res.json())
  .then(data => {
    if (data.status === "success") {
      document.getElementById("msg").innerText = "Member registered successfully!";
      document.getElementById("name").value = "";
      document.getElementById("plate").value = "";
      document.getElementById("uid").value = "";
    } else {
      document.getElementById("msg").innerText = "Registration failed";
    }
  })
  .catch(err => {
    console.error(err);
    alert("Server error");
  });
}