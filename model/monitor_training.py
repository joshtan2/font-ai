"""
Live Training Monitor — serves a localhost dashboard showing loss curves.

Reads the FontDiffuser training log file and displays an auto-refreshing
plot at http://localhost:8085

Usage:
    python model/monitor_training.py
    python model/monitor_training.py --log path/to/fontdiffuser_training.log
    python model/monitor_training.py --port 9090
"""

import argparse
import json
import os
import re
import sys
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

# Default log path
DEFAULT_LOG = (
    Path(__file__).resolve().parent.parent.parent
    / "FontDiffuser"
    / "outputs"
    / "font-ai"
    / "sans-serif_phase1"
    / "fontdiffuser_training.log"
)


def parse_log(log_path: str) -> list[dict]:
    """Parse the FontDiffuser training log into a list of {step, loss} dicts."""
    pattern = re.compile(
        r"Global Step (\d+) => train_loss = ([\d.eE+-]+)"
    )
    entries = []
    try:
        with open(log_path, "r") as f:
            for line in f:
                m = pattern.search(line)
                if m:
                    entries.append({
                        "step": int(m.group(1)),
                        "loss": float(m.group(2)),
                    })
    except FileNotFoundError:
        pass
    return entries


DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>FontDiffuser Training Monitor</title>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }
  body {
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    background: #0d1117; color: #c9d1d9;
  }
  .header {
    padding: 16px 24px; border-bottom: 1px solid #21262d;
    display: flex; align-items: center; justify-content: space-between;
  }
  .header h1 { font-size: 1.2rem; font-weight: 600; }
  .header .status {
    font-size: 0.8rem; padding: 3px 10px;
    border-radius: 12px; background: #1f6feb22; color: #58a6ff;
  }
  .stats {
    display: flex; gap: 20px; padding: 12px 24px;
    border-bottom: 1px solid #21262d; flex-wrap: wrap;
  }
  .stat { text-align: center; min-width: 100px; }
  .stat .value { font-size: 1.3rem; font-weight: 700; color: #58a6ff; }
  .stat .label { font-size: 0.7rem; color: #8b949e; margin-top: 2px; }
  .chart-wrap {
    position: relative; width: 100%;
    height: calc(100vh - 150px); padding: 16px 24px 8px 24px;
  }
  canvas { width: 100% !important; height: 100% !important; }
  .legend {
    position: absolute; top: 24px; right: 36px;
    font-size: 0.75rem; display: flex; gap: 16px;
  }
  .legend span::before {
    content: ''; display: inline-block;
    width: 10px; height: 10px; border-radius: 2px;
    margin-right: 4px; vertical-align: middle;
  }
  .legend .raw::before { background: #58a6ff; }
  .legend .smooth::before { background: #f0883e; }
  .footer {
    text-align: center; padding: 4px;
    font-size: 0.7rem; color: #484f58;
  }
</style>
</head>
<body>
  <div class="header">
    <h1>FontDiffuser — Phase 1 Training</h1>
    <span class="status" id="status">Connecting...</span>
  </div>
  <div class="stats">
    <div class="stat"><div class="value" id="cur-step">—</div><div class="label">Current Step</div></div>
    <div class="stat"><div class="value" id="cur-loss">—</div><div class="label">Latest Loss</div></div>
    <div class="stat"><div class="value" id="min-loss">—</div><div class="label">Min Loss</div></div>
    <div class="stat"><div class="value" id="data-pts">—</div><div class="label">Data Points</div></div>
  </div>
  <div class="chart-wrap">
    <canvas id="chart"></canvas>
    <div class="legend">
      <span class="raw">Raw Loss</span>
      <span class="smooth">Smoothed (SMA-10)</span>
    </div>
  </div>
  <div class="footer">Auto-refreshes every 10 seconds</div>

<script>
// Pure canvas chart — no external dependencies
const canvas = document.getElementById('chart');
const ctx = canvas.getContext('2d');

function sma(arr, w) {
  const r = [];
  for (let i = 0; i < arr.length; i++) {
    const s = Math.max(0, i - w + 1);
    const sl = arr.slice(s, i + 1);
    r.push(sl.reduce((a, b) => a + b, 0) / sl.length);
  }
  return r;
}

function drawChart(steps, losses) {
  const dpr = window.devicePixelRatio || 1;
  const rect = canvas.getBoundingClientRect();
  canvas.width = rect.width * dpr;
  canvas.height = rect.height * dpr;
  ctx.scale(dpr, dpr);
  const W = rect.width, H = rect.height;

  const pad = { l: 64, r: 20, t: 20, b: 40 };
  const cw = W - pad.l - pad.r;
  const ch = H - pad.t - pad.b;

  const smoothed = sma(losses, 10);

  const xMin = Math.min(...steps);
  const xMax = Math.max(...steps);
  const yMin = 0;
  const yMax = Math.max(...losses) * 1.1;

  function tx(v) { return pad.l + ((v - xMin) / (xMax - xMin || 1)) * cw; }
  function ty(v) { return pad.t + ch - ((v - yMin) / (yMax - yMin || 1)) * ch; }

  // Background
  ctx.fillStyle = '#0d1117';
  ctx.fillRect(0, 0, W, H);

  // Grid lines
  ctx.strokeStyle = '#21262d';
  ctx.lineWidth = 1;
  const yTicks = 6;
  ctx.font = '11px Segoe UI, system-ui, sans-serif';
  ctx.fillStyle = '#8b949e';
  ctx.textAlign = 'right';
  for (let i = 0; i <= yTicks; i++) {
    const v = yMin + (yMax - yMin) * (i / yTicks);
    const y = ty(v);
    ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(W - pad.r, y); ctx.stroke();
    ctx.fillText(v.toFixed(3), pad.l - 6, y + 4);
  }
  const xTicks = Math.min(steps.length, 8);
  ctx.textAlign = 'center';
  for (let i = 0; i <= xTicks; i++) {
    const v = xMin + (xMax - xMin) * (i / xTicks);
    const x = tx(v);
    ctx.beginPath(); ctx.moveTo(x, pad.t); ctx.lineTo(x, pad.t + ch); ctx.stroke();
    ctx.fillText(Math.round(v).toLocaleString(), x, H - pad.b + 16);
  }

  // Axis labels
  ctx.fillStyle = '#8b949e';
  ctx.textAlign = 'center';
  ctx.fillText('Training Step', W / 2, H - 4);
  ctx.save();
  ctx.translate(14, H / 2);
  ctx.rotate(-Math.PI / 2);
  ctx.fillText('Loss', 0, 0);
  ctx.restore();

  // Raw loss dots
  ctx.fillStyle = 'rgba(88, 166, 255, 0.45)';
  for (let i = 0; i < steps.length; i++) {
    ctx.beginPath();
    ctx.arc(tx(steps[i]), ty(losses[i]), 3, 0, Math.PI * 2);
    ctx.fill();
  }

  // Smoothed line
  if (steps.length > 1) {
    ctx.strokeStyle = '#f0883e';
    ctx.lineWidth = 2.5;
    ctx.lineJoin = 'round';
    ctx.beginPath();
    ctx.moveTo(tx(steps[0]), ty(smoothed[0]));
    for (let i = 1; i < steps.length; i++) {
      ctx.lineTo(tx(steps[i]), ty(smoothed[i]));
    }
    ctx.stroke();
  }
}

async function refresh() {
  try {
    const res = await fetch('/api/data');
    const data = await res.json();
    if (!data.length) {
      document.getElementById('status').textContent = 'Waiting for data...';
      return;
    }

    const steps = data.map(d => d.step);
    const losses = data.map(d => d.loss);

    drawChart(steps, losses);

    const last = data[data.length - 1];
    const minLoss = Math.min(...losses);
    document.getElementById('cur-step').textContent = last.step.toLocaleString();
    document.getElementById('cur-loss').textContent = last.loss.toFixed(6);
    document.getElementById('min-loss').textContent = minLoss.toFixed(6);
    document.getElementById('data-pts').textContent = data.length;
    document.getElementById('status').textContent = '\u25cf Live';
    document.getElementById('status').style.background = '#23863522';
    document.getElementById('status').style.color = '#3fb950';
  } catch (e) {
    document.getElementById('status').textContent = '\u25cf Disconnected';
    document.getElementById('status').style.color = '#f85149';
  }
}

window.addEventListener('resize', refresh);
refresh();
setInterval(refresh, 10000);
</script>
</body>
</html>
"""


class MonitorHandler(SimpleHTTPRequestHandler):
    """Custom handler that serves the dashboard and log data."""

    log_path: str = ""

    def do_GET(self):
        if self.path == "/" or self.path == "/index.html":
            self._send_html(DASHBOARD_HTML)
        elif self.path == "/api/data":
            data = parse_log(self.log_path)
            self._send_json(data)
        else:
            self.send_error(404)

    def _send_html(self, html: str):
        body = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        """Suppress default request logging to keep terminal clean."""
        pass


def main():
    parser = argparse.ArgumentParser(description="Live training monitor dashboard")
    parser.add_argument(
        "--log", type=str, default=str(DEFAULT_LOG),
        help="Path to fontdiffuser_training.log",
    )
    parser.add_argument("--port", type=int, default=8085, help="Port to serve on")
    args = parser.parse_args()

    log_path = os.path.abspath(args.log)
    if not os.path.isfile(log_path):
        print(f"WARNING: Log file not found at {log_path}")
        print("  The dashboard will show data once the file appears.\n")
    else:
        entries = parse_log(log_path)
        print(f"Found {len(entries)} data points in log file.")

    MonitorHandler.log_path = log_path

    server = HTTPServer(("127.0.0.1", args.port), MonitorHandler)
    print(f"\n  Training Monitor running at http://localhost:{args.port}")
    print(f"  Watching: {log_path}")
    print(f"  Press Ctrl+C to stop.\n")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
        server.server_close()


if __name__ == "__main__":
    main()
