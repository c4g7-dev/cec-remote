#!/usr/bin/env python3
# cec_server_web.py – CEC Server + Web UI mit konfigurierbaren HDMI Ports

from flask import Flask, jsonify, request
import subprocess
import threading
import time
import json
import os

app = Flask(__name__)

# ── Config ────────────────────────────────────────────────────────────────────

CONFIG_FILE = os.path.join(os.path.dirname(__file__), 'config.json')

DEFAULT_CONFIG = {
    "controller_hdmi": 3,   # HDMI Port des Banana Pi / CEC Controllers
    "pc_hdmi":         1,   # HDMI Port des PCs
    "on_delay":       1.5,  # Sekunden warten nach 'on 0' bevor HDMI Switch
}

def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, 'r') as f:
            data = json.load(f)
        # Fehlende Keys mit Defaults auffüllen
        for k, v in DEFAULT_CONFIG.items():
            data.setdefault(k, v)
        return data
    return DEFAULT_CONFIG.copy()

def save_config(cfg):
    with open(CONFIG_FILE, 'w') as f:
        json.dump(cfg, f, indent=2)

config = load_config()

# ── State ─────────────────────────────────────────────────────────────────────

cec_proc = None
cec_lock  = threading.Lock()

tv_state = {
    "power":  "unknown",
    "input":  "unknown",
}

# ── Helpers ───────────────────────────────────────────────────────────────────

def hdmi_cmd(port: int) -> str:
    """Gibt den CEC TX Befehl für einen HDMI Port zurück."""
    return f'tx 1F:82:{port}0:00'

# ── CEC Reader Thread ─────────────────────────────────────────────────────────

def cec_reader():
    while True:
        try:
            line = cec_proc.stdout.readline()
            if not line:
                continue
            if b'power status: on' in line:
                tv_state["power"] = "on"
            elif b'power status: standby' in line:
                tv_state["power"] = "standby"
        except Exception:
            pass

def start_cec():
    global cec_proc
    cec_proc = subprocess.Popen(
        ['cec-client', '-d', '1'],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL
    )
    time.sleep(3)
    threading.Thread(target=cec_reader, daemon=True).start()
    print("CEC Client gestartet")
    print(f"  Controller HDMI: {config['controller_hdmi']}")
    print(f"  PC HDMI:         {config['pc_hdmi']}")

def send_cec(command: str, delay_after: float = 0.2):
    with cec_lock:
        cec_proc.stdin.write((command + '\n').encode())
        cec_proc.stdin.flush()
        time.sleep(delay_after)

# ── Power ─────────────────────────────────────────────────────────────────────

def do_tv_on():
    """TV einschalten und auf PC-HDMI wechseln."""
    send_cec('on 0', config['on_delay'])
    send_cec(hdmi_cmd(config['pc_hdmi']), 0.5)
    tv_state["power"] = "on"
    tv_state["input"] = f"HDMI {config['pc_hdmi']}"

def do_tv_off():
    """Auf Controller-HDMI wechseln, dann Standby."""
    send_cec(hdmi_cmd(config['controller_hdmi']), 0.4)
    send_cec('standby 0', 0.2)
    tv_state["power"] = "standby"

@app.route('/tv/on', methods=['POST'])
def tv_on():
    threading.Thread(target=do_tv_on, daemon=True).start()
    tv_state["power"] = "on"
    return jsonify({"ok": True})

@app.route('/tv/off', methods=['POST'])
def tv_off():
    threading.Thread(target=do_tv_off, daemon=True).start()
    tv_state["power"] = "standby"
    return jsonify({"ok": True})

# ── HDMI ──────────────────────────────────────────────────────────────────────

@app.route('/tv/input/<int:hdmi>', methods=['POST'])
def switch_input(hdmi):
    if hdmi not in (1, 2, 3):
        return jsonify({"ok": False, "error": "Ungültiger Port"}), 400
    send_cec(hdmi_cmd(hdmi), 0.3)
    tv_state["input"] = f"HDMI {hdmi}"
    return jsonify({"ok": True, "input": tv_state["input"]})

# ── Config API ────────────────────────────────────────────────────────────────

@app.route('/config', methods=['GET'])
def get_config():
    return jsonify(config)

@app.route('/config', methods=['POST'])
def set_config():
    data = request.get_json(silent=True) or {}
    allowed = set(DEFAULT_CONFIG.keys())
    for k, v in data.items():
        if k in allowed:
            config[k] = v
    save_config(config)
    return jsonify({"ok": True, "config": config})

# ── Status ────────────────────────────────────────────────────────────────────

@app.route('/tv/status', methods=['GET'])
def status():
    send_cec('pow 0', 0.2)
    return jsonify({
        "power":  tv_state["power"],
        "input":  tv_state["input"],
        "config": config,
    })

# ── Web UI ────────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return r'''<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>CEC Remote</title>
<style>
  @import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=Bebas+Neue&display=swap');

  :root {
    --bg: #080808; --panel: #111; --panel2: #161616;
    --border: #2a2a2a; --accent: #c8ff00; --accent2: #00e5ff;
    --danger: #ff3b3b; --muted: #3a3a3a; --text: #e8e8e8; --text2: #555; --r: 10px;
  }

  * { margin:0; padding:0; box-sizing:border-box; -webkit-tap-highlight-color:transparent; }

  body {
    background: var(--bg); color: var(--text);
    font-family: 'Space Mono', monospace;
    min-height: 100vh; display: flex; flex-direction: column; align-items: center;
    padding: 24px 12px 48px;
  }

  header {
    width: 100%; max-width: 420px;
    display: flex; align-items: center; justify-content: space-between;
    margin-bottom: 20px; padding: 0 4px;
  }

  .logo { font-family: 'Bebas Neue', sans-serif; font-size: 32px; letter-spacing: 3px; color: var(--accent); }

  .status-pill {
    display: flex; align-items: center; gap: 7px; padding: 6px 12px;
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 999px; font-size: 10px; color: var(--text2); letter-spacing: 1px;
  }

  .dot { width: 7px; height: 7px; border-radius: 50%; background: var(--muted); transition: background .4s, box-shadow .4s; }
  .dot.on  { background: var(--accent2); box-shadow: 0 0 8px var(--accent2); }
  .dot.off { background: var(--danger);  box-shadow: 0 0 8px var(--danger); }

  .remote { width: 100%; max-width: 420px; display: flex; flex-direction: column; gap: 12px; }

  .card {
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 16px; padding: 16px;
    display: flex; flex-direction: column; gap: 10px;
  }

  .card-label { font-size: 9px; letter-spacing: 3px; text-transform: uppercase; color: var(--text2); }

  .row { display: flex; gap: 8px; }

  .btn {
    flex: 1; padding: 14px 8px;
    border: 1px solid var(--border); border-radius: var(--r);
    background: var(--panel2); color: var(--text);
    font-family: 'Space Mono', monospace; font-size: 11px;
    cursor: pointer; transition: background .12s, transform .08s;
    display: flex; flex-direction: column; align-items: center; gap: 5px;
    user-select: none;
  }
  .btn:active { transform: scale(0.94); background: #1f1f1f; }
  .btn .icon  { font-size: 18px; line-height: 1; }
  .btn .lbl   { font-size: 8px; color: var(--text2); letter-spacing: 1px; }

  .btn.on  { background: var(--accent); border-color: var(--accent); color: #000; }
  .btn.on .lbl { color: #555; }
  .btn.on:active { background: #b0e000; }
  .btn.off { border-color: var(--danger); color: var(--danger); }
  .btn.off:active { background: #1a0000; }


  .hdmi-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }
  .hdmi-btn {
    padding: 12px 4px; border: 1px solid var(--border); border-radius: var(--r);
    background: var(--panel2); color: var(--text2);
    font-family: 'Space Mono', monospace; font-size: 10px;
    cursor: pointer; text-align: center; transition: all .12s; user-select: none;
  }
  .hdmi-btn:active { transform: scale(0.94); }
  .hdmi-btn.active { border-color: var(--accent2); color: var(--accent2); background: rgba(0,229,255,0.06); }
  .hdmi-btn.is-controller { border-color: #444; }
  .hdmi-btn.is-pc         { border-color: #444; }

  /* Config Section */
  .cfg-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }

  .cfg-item { display: flex; flex-direction: column; gap: 5px; }
  .cfg-item label { font-size: 8px; color: var(--text2); letter-spacing: 2px; text-transform: uppercase; }

  .cfg-input {
    padding: 9px 10px;
    background: var(--panel2); border: 1px solid var(--border);
    border-radius: var(--r); color: var(--text);
    font-family: 'Space Mono', monospace; font-size: 13px; text-align: center;
    width: 100%;
  }
  .cfg-input:focus { outline: none; border-color: var(--accent2); }

  .cfg-save {
    padding: 10px; background: var(--panel2);
    border: 1px solid var(--accent); border-radius: var(--r);
    color: var(--accent); font-family: 'Space Mono', monospace;
    font-size: 10px; letter-spacing: 2px; cursor: pointer;
    transition: background .12s;
  }
  .cfg-save:hover  { background: rgba(200,255,0,0.08); }
  .cfg-save:active { transform: scale(0.97); }

  .cfg-hint { font-size: 8px; color: var(--text2); letter-spacing: 1px; line-height: 1.6; }

  #toast {
    position: fixed; bottom: 20px; left: 50%;
    transform: translateX(-50%) translateY(60px);
    background: var(--panel); border: 1px solid var(--border);
    border-radius: 999px; padding: 8px 18px;
    font-size: 11px; color: var(--text); letter-spacing: 1px;
    transition: transform 0.25s cubic-bezier(0.34,1.56,0.64,1);
    white-space: nowrap; z-index: 999;
  }
  #toast.show { transform: translateX(-50%) translateY(0); }
</style>
</head>
<body>

<header>
  <div class="logo">REMOTE</div>
  <div class="status-pill">
    <div class="dot" id="dot"></div>
    <span id="status-txt">UNBEKANNT</span>
  </div>
</header>

<div class="remote">

  <!-- Power -->
  <div class="card">
    <div class="card-label">Power</div>
    <div class="row">
      <button class="btn on"  onclick="api('/tv/on')">  <span class="icon">⏻</span><span class="lbl">AN</span>  </button>
      <button class="btn off" onclick="api('/tv/off')"> <span class="icon">⏻</span><span class="lbl">AUS</span> </button>
    </div>
  </div>

  <!-- HDMI -->
  <div class="card">
    <div class="card-label">HDMI Input</div>
    <div class="hdmi-grid">
      <button class="hdmi-btn" id="hdmi-1" onclick="switchInput(1)">HDMI 1</button>
      <button class="hdmi-btn" id="hdmi-2" onclick="switchInput(2)">HDMI 2</button>
      <button class="hdmi-btn" id="hdmi-3" onclick="switchInput(3)">HDMI 3</button>
    </div>
  </div>

  <!-- Config -->
  <div class="card">
    <div class="card-label">Einstellungen</div>
    <div class="cfg-hint">
      CONTROLLER = HDMI Port des Banana Pi &nbsp;|&nbsp; PC = HDMI Port des PCs<br>
      TV AN → schaltet auf PC-Port &nbsp;|&nbsp; TV AUS → wechselt auf Controller-Port
    </div>
    <div class="cfg-grid">
      <div class="cfg-item">
        <label>Controller HDMI</label>
        <input class="cfg-input" type="number" id="cfg-controller" min="1" max="4" value="2">
      </div>
      <div class="cfg-item">
        <label>PC HDMI</label>
        <input class="cfg-input" type="number" id="cfg-pc" min="1" max="4" value="1">
      </div>

    </div>
    <button class="cfg-save" onclick="saveConfig()">SPEICHERN</button>
  </div>

</div>

<div id="toast"></div>

<script>
  let toastTimer;
  function toast(msg) {
    const t = document.getElementById('toast');
    t.textContent = msg;
    t.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => t.classList.remove('show'), 1400);
  }

  async function api(endpoint) {
    try {
      const r = await fetch(endpoint, { method: 'POST' });
      const d = await r.json();
      toast(endpoint.split('/').slice(-1)[0].toUpperCase());
      setTimeout(fetchStatus, 400);
    } catch(e) { toast('FEHLER'); }
  }

  async function switchInput(n) {
    try {
      await fetch('/tv/input/' + n, { method: 'POST' });
      setActiveHdmi(n);
      toast('HDMI ' + n);
    } catch(e) { toast('FEHLER'); }
  }

  async function saveConfig() {
    const cfg = {
      controller_hdmi: parseInt(document.getElementById('cfg-controller').value),
      pc_hdmi:         parseInt(document.getElementById('cfg-pc').value),

    };
    try {
      await fetch('/config', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(cfg)
      });
      toast('GESPEICHERT');
      updateHdmiLabels(cfg.controller_hdmi, cfg.pc_hdmi);
    } catch(e) { toast('FEHLER'); }
  }

  function setActiveHdmi(n) {
    document.querySelectorAll('.hdmi-btn').forEach(b => b.classList.remove('active'));
    document.getElementById('hdmi-' + n)?.classList.add('active');
  }

  function updateHdmiLabels(ctrlPort, pcPort) {
    for (let i = 1; i <= 3; i++) {
      const btn = document.getElementById('hdmi-' + i);
      if (!btn) continue;
      btn.classList.remove('is-controller', 'is-pc');
      let label = 'HDMI ' + i;
      if (i === ctrlPort) { label += '\n🍌'; btn.classList.add('is-controller'); }
      if (i === pcPort)   { label += '\n🖥'; btn.classList.add('is-pc'); }
      btn.textContent = label;
    }
  }

  async function fetchStatus() {
    try {
      const r = await fetch('/tv/status');
      const d = await r.json();
      const dot = document.getElementById('dot');
      const txt = document.getElementById('status-txt');
      if      (d.power === 'on')      { dot.className = 'dot on';  txt.textContent = 'AN'; }
      else if (d.power === 'standby') { dot.className = 'dot off'; txt.textContent = 'STANDBY'; }
      else                            { dot.className = 'dot';     txt.textContent = 'UNBEKANNT'; }

      if (d.input && d.input.startsWith('HDMI')) setActiveHdmi(d.input.split(' ')[1]);

      if (d.config) {
        document.getElementById('cfg-controller').value = d.config.controller_hdmi;
        document.getElementById('cfg-pc').value         = d.config.pc_hdmi;
        updateHdmiLabels(d.config.controller_hdmi, d.config.pc_hdmi);
      }
    } catch(e) {}
  }

  fetchStatus();
  setInterval(fetchStatus, 5000);
</script>
</body>
</html>'''

if __name__ == '__main__':
    start_cec()
    app.run(host='0.0.0.0', port=5001)
