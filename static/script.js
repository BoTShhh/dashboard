fetch("https://honeypot.local:5000/api/latest")
  .then(response => response.json())
  .then(data => {
    const container = document.getElementById("attack-events");
    container.innerHTML = "";

    data.forEach(event => {
      const el = document.createElement("div");
      el.classList.add("event");
      el.textContent = `${event["@timestamp"]} - ${event["message"]}`;
      container.appendChild(el);
    });
  })
  .catch(error => {
    console.error("Error loading attack events:", error);
  });
