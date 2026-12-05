from .config import AppConfig


class WebGUIRenderer:
    def __init__(self, cfg: AppConfig):
        self.cfg = cfg

    def render(self) -> str:
        backend_label = self.cfg.runtime_backend.upper()
        return f"""<!DOCTYPE html>
<html lang="hu">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ST 2022-7 Redundancy Gateway ({backend_label})</title>
  <style>
    :root {{
      --bg: #0f172a;
      --card: #1e293b;
      --border: #334155;
      --text: #f1f5f9;
      --muted: #94a3b8;
      --red: #ef4444;
      --blue: #3b82f6;
      --green: #10b981;
      --accent: #6366f1;
    }}
    * {{ box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
    body {{ background: var(--bg); color: var(--text); margin: 0; padding: 24px; }}
    .container {{ max-width: 1200px; margin: 0 auto; }}
    header {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 24px; border-bottom: 1px solid var(--border); padding-bottom: 16px; }}
    h1 {{ margin: 0; font-size: 1.5rem; display: flex; align-items: center; gap: 10px; }}
    .badge-red {{ background: rgba(239,68,68,0.2); color: #fca5a5; border: 1px solid var(--red); padding: 2px 8px; border-radius: 4px; font-size: 0.8rem; }}
    .badge-blue {{ background: rgba(59,130,246,0.2); color: #93c5fd; border: 1px solid var(--blue); padding: 2px 8px; border-radius: 4px; font-size: 0.8rem; }}
    .badge-rt {{ background: rgba(99,102,241,0.2); color: #c7d2fe; border: 1px solid var(--accent); padding: 2px 8px; border-radius: 4px; font-size: 0.8rem; }}
    .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
    @media (max-width: 900px) {{ .grid {{ grid-template-columns: 1fr; }} }}
    .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 20px; }}
    .card h2 {{ margin-top: 0; font-size: 1.1rem; color: var(--text); margin-bottom: 16px; }}
    label {{ display: block; font-size: 0.85rem; color: var(--muted); margin-bottom: 6px; margin-top: 12px; }}
    input, textarea {{ width: 100%; background: #0f172a; border: 1px solid var(--border); color: var(--text); padding: 10px; border-radius: 6px; font-size: 0.9rem; }}
    textarea {{ font-family: "Fira Code", monospace; height: 220px; resize: vertical; line-height: 1.4; }}
    input:focus, textarea:focus {{ outline: none; border-color: var(--accent); }}
    .row {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 12px; }}
    button {{ background: var(--accent); color: white; border: none; padding: 10px 16px; border-radius: 6px; font-weight: 600; cursor: pointer; font-size: 0.9rem; transition: opacity 0.15s; }}
    button:hover {{ opacity: 0.9; }}
    button.secondary {{ background: #334155; }}
    button.danger {{ background: rgba(239,68,68,0.2); color: #fca5a5; border: 1px solid var(--red); padding: 5px 10px; font-size: 0.8rem; }}
    .actions {{ display: flex; gap: 10px; margin-top: 16px; align-items: center; }}
    .alert {{ padding: 12px; border-radius: 6px; margin-top: 14px; font-size: 0.85rem; display: none; }}
    .alert.error {{ background: rgba(239,68,68,0.15); border: 1px solid var(--red); color: #fca5a5; }}
    .alert.success {{ background: rgba(16,185,129,0.15); border: 1px solid var(--green); color: #6ee7b7; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 0.88rem; }}
    th, td {{ text-align: left; padding: 10px 12px; border-bottom: 1px solid var(--border); }}
    th {{ color: var(--muted); font-weight: 500; }}
    .status-dot {{ display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: var(--green); margin-right: 6px; }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <h1>ST 2022-7 Gateway <span class="badge-red">RED Ingest</span> <span class="badge-blue">BLUE Cloner</span> <span class="badge-rt">{backend_label}</span></h1>
      <div style="font-size: 0.85rem; color: var(--muted);">
        NICs: <strong>{self.cfg.red_if_ip}</strong> (Red) &rarr; <strong>{self.cfg.blue_if_ip}</strong> (Blue)
      </div>
    </header>

    <div class="grid">
      <div class="card">
        <div style="display:flex; justify-content:space-between; align-items:center;">
          <h2 style="margin:0;">1. Forrás (Red) SDP megadása</h2>
          <label style="margin:0; cursor:pointer; color:#93c5fd; font-size:0.85rem;">
            📁 .sdp fájl betöltése
            <input type="file" id="sdpFile" accept=".sdp,.txt" style="display:none;" onchange="loadSdpFile(event)">
          </label>
        </div>

        <label for="redSdp">Eredeti Red SDP tartalom:</label>
        <textarea id="redSdp" placeholder="v=0&#10;o=- 12345 12345 IN IP4 192.168.10.100&#10;s=Studio Audio 1&#10;c=IN IP4 239.1.10.20/32&#10;t=0 0&#10;m=audio 5004 RTP/AVP 96&#10;a=rtpmap:96 L24/48000/2&#10;a=ptime:1"></textarea>

        <div class="row">
          <div>
            <label for="streamName">Stream név (opcionális):</label>
            <input type="text" id="streamName" placeholder="pl. studio-mic-1">
          </div>
          <div>
            <label for="blueIp">Blue Multicast IP (opcionális):</label>
            <input type="text" id="blueIp" placeholder="Auto (2. oktett + 1)">
          </div>
          <div>
            <label for="bluePort">Blue Port (opcionális):</label>
            <input type="number" id="bluePort" placeholder="Auto (megegyezik)">
          </div>
        </div>

        <div class="actions">
          <button onclick="createStream()">Példány indítása & 2022-7 SDP generálása</button>
        </div>
        <div id="alertBox" class="alert"></div>
      </div>

      <div class="card">
        <h2>2. Vevő oldali ST 2022-7 SDP</h2>
        <label for="receiverSdp">Generált DUP SDP (Red + Blue):</label>
        <textarea id="receiverSdp" readonly placeholder="Itt jelenik meg a kész, vevő eszközbe tölthető ST 2022-7 SDP..."></textarea>

        <div class="actions">
          <button class="secondary" onclick="copySdp()">📋 Vágólapra másolás</button>
          <button class="secondary" onclick="downloadSdp()">💾 Letöltés (.sdp)</button>
        </div>
      </div>
    </div>

    <div class="card" style="margin-top: 20px;">
      <div style="display:flex; justify-content:space-between; align-items:center;">
        <h2 style="margin:0;">Aktív Blue klónozó példányok ({backend_label})</h2>
        <button class="secondary" style="padding:6px 12px; font-size:0.8rem;" onclick="loadStreams()">🔄 Frissítés</button>
      </div>
      <table>
        <thead>
          <tr>
            <th>Konténer / Pod neve</th>
            <th>Állapot</th>
            <th>Red Multicast (Forrás)</th>
            <th>Blue Multicast (Klón)</th>
            <th style="text-align:right;">Művelet</th>
          </tr>
        </thead>
        <tbody id="streamsTable">
          <tr><td colspan="5" style="color:var(--muted);">Betöltés...</td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <script>
    let lastStreamName = "st2022-7-stream";

    function showAlert(msg, type) {{
      const box = document.getElementById("alertBox");
      box.textContent = msg;
      box.className = "alert " + type;
      box.style.display = "block";
    }}

    function loadSdpFile(event) {{
      const file = event.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = function(e) {{
        document.getElementById("redSdp").value = e.target.result;
        if (!document.getElementById("streamName").value) {{
          document.getElementById("streamName").value = file.name.replace(/\\.[^/.]+$/, "");
        }}
      }};
      reader.readAsText(file);
    }}

    async function createStream() {{
      const redSdp = document.getElementById("redSdp").value.trim();
      const streamName = document.getElementById("streamName").value.trim();
      const blueIp = document.getElementById("blueIp").value.trim();
      const bluePortVal = document.getElementById("bluePort").value.trim();

      if (!redSdp) {{
        showAlert("Kérlek illeszd be a Red SDP tartalmát!", "error");
        return;
      }}

      const payload = {{
        red_sdp: redSdp,
        stream_name: streamName || null,
        blue_multicast_ip: blueIp || null,
        blue_port: bluePortVal ? parseInt(bluePortVal, 10) : null
      }};

      try {{
        const res = await fetch("/streams", {{
          method: "POST",
          headers: {{ "Content-Type": "application/json" }},
          body: JSON.stringify(payload)
        }});
        const data = await res.json();

        if (!res.ok) {{
          showAlert("Hiba: " + (data.detail || "Ismeretlen hiba"), "error");
          return;
        }}

        document.getElementById("receiverSdp").value = data.receiver_sdp;
        lastStreamName = data.stream_id;
        showAlert(`Sikeres! Példány elindítva (${{data.container_name}}). Blue cím: ${{data.blue.multicast_ip}}:${{data.blue.port}}`, "success");
        loadStreams();
      }} catch (err) {{
        showAlert("Hálózati hiba: " + err.message, "error");
      }}
    }}

    function copySdp() {{
      const sdp = document.getElementById("receiverSdp").value;
      if (!sdp) return;
      navigator.clipboard.writeText(sdp);
      showAlert("A vevő oldali SDP a vágólapra másolva!", "success");
    }}

    function downloadSdp() {{
      const sdp = document.getElementById("receiverSdp").value;
      if (!sdp) return;
      const blob = new Blob([sdp], {{ type: "application/sdp" }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${{lastStreamName}}-2022-7.sdp`;
      a.click();
      URL.revokeObjectURL(url);
    }}

    async function loadStreams() {{
      const tbody = document.getElementById("streamsTable");
      try {{
        const res = await fetch("/streams");
        const streams = await res.json();
        if (streams.length === 0) {{
          tbody.innerHTML = '<tr><td colspan="5" style="color:var(--muted);">Nincs aktív klónozó példány.</td></tr>';
          return;
        }}
        tbody.innerHTML = streams.map(s => `
          <tr>
            <td><strong>${{s.container_name}}</strong></td>
            <td><span class="status-dot"></span>${{s.status}}</td>
            <td><span class="badge-red">${{s.red_ip || "-"}}</span></td>
            <td><span class="badge-blue">${{s.blue_ip || "-"}}</span></td>
            <td style="text-align:right;">
              <button class="danger" onclick="deleteStream('${{s.stream_id}}')">Leállítás & Törlés</button>
            </td>
          </tr>
        `).join("");
      }} catch (e) {{
        tbody.innerHTML = '<tr><td colspan="5" style="color:#fca5a5;">Hiba a lista lekérésekor.</td></tr>';
      }}
    }}

    async function deleteStream(streamId) {{
      if (!confirm(`Biztosan leállítod és törlöd a(z) ${{streamId}} klónozó példányt?`)) return;
      await fetch(`/streams/${{streamId}}`, {{ method: "DELETE" }});
      loadStreams();
    }}

    loadStreams();
  </script>
</body>
</html>"""