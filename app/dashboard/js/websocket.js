// Keeps one WebSocket open to /ws/live and reconnects after a drop.
function connectLive(onMessage, onStatus, onReconnect) {
  let delay = 1000;
  let firstConnect = true;
  function open() {
    const scheme = location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${scheme}://${location.host}/ws/live`);
    ws.onopen = () => {
      delay = 1000;
      onStatus(true);
      if (!firstConnect) onReconnect();   // we may have missed updates: reload from REST
      firstConnect = false;
    };
    ws.onmessage = (event) => {
      try { onMessage(JSON.parse(event.data)); } catch (e) { console.warn("Bad message", e); }
    };
    ws.onclose = () => {
      onStatus(false);
      setTimeout(open, delay);
      delay = Math.min(delay * 2, 15000);
    };
    ws.onerror = () => ws.close();
  }
  open();
}
