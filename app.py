#!/usr/bin/env python3
"""
WiFi Marauder Viewer - Dashboard web para escaneos WiFi del M5StickC.
Lee el log serial generado por PuTTY, parsea redes detectadas y ofrece:
  - Vista HTML con tabla deduplicada por BSSID
  - API JSON en /api/scan.json para integracion con sec-dashboard o Splunk (HEC)
  - Export CSV en /api/scan.csv
  - Envio directo a Splunk HEC via POST (opcional, variable de entorno)

Uso:
  python app.py
  python app.py --log /ruta/log.log --port 5000

Variables de entorno:
  MARAUDER_LOG_FILE   Ruta al log de PuTTY (default: logs/wifi_scan_marauder.log)
  MARAUDER_PORT       Puerto del servidor (default: 5000)
  MARAUDER_HOST       Host de binding (default: 127.0.0.1)
  MARAUDER_REFRESH    Segundos entre refrescos (default: 5)
  SPLUNK_HEC_URL      URL del Splunk HEC ej: https://127.0.0.1:8088/services/collector
  SPLUNK_HEC_TOKEN    Token del HEC de Splunk
  SPLUNK_HEC_CA       Certificado (PEM) de tu Splunk, si usa uno propio
  SPLUNK_HEC_INSECURE Pon 1 solo para pruebas: no comprueba el certificado
"""

import argparse
import csv
import io
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, Response, jsonify, render_template_string, request

# ---------------------------------------------------------------------------
# Configuracion
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_LOG = BASE_DIR / "logs" / "wifi_scan_marauder.log"

# Regex para lineas del Marauder: Ch: 6 ... RSSI: -85 ... BSSID: xx:xx ESSID: name
LINE_RE = re.compile(
    r"Ch:\s*(\d+).*?RSSI:\s*(-?\d+).*?BSSID:\s*([0-9a-fA-F:]{17}).*?ESSID:\s*(.+?)\s*$",
    re.IGNORECASE,
)

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Template HTML
# ---------------------------------------------------------------------------

TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="utf-8">
    <meta http-equiv="refresh" content="{{ refresh }}">
    <title>WiFi Scan - Marauder Viewer</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: "Courier New", monospace; background: #0d1117; color: #c9d1d9; padding: 1.5em; }
        h1 { color: #58a6ff; margin-bottom: 0.3em; font-size: 1.3em; }
        .meta { color: #8b949e; font-size: 0.85em; margin-bottom: 1em; }
        .actions { margin-bottom: 1em; }
        .actions a { color: #58a6ff; text-decoration: none; margin-right: 1em; font-size: 0.9em; }
        .actions a:hover { text-decoration: underline; }
        table { border-collapse: collapse; width: 100%; font-size: 0.9em; }
        th, td { border: 1px solid #30363d; padding: 6px 10px; text-align: left; }
        th { background: #161b22; color: #58a6ff; position: sticky; top: 0; }
        tr:hover { background: #161b22; }
        .rssi-good { color: #3fb950; }
        .rssi-mid  { color: #d29922; }
        .rssi-bad  { color: #f85149; }
        .footer { margin-top: 1em; color: #8b949e; font-size: 0.8em; }
    </style>
</head>
<body>
    <h1>WiFi Scan - M5StickC Marauder</h1>
    <div class="meta">{{ count }} redes unicas | Log: {{ log_file }} | Actualizacion: {{ refresh }}s</div>
    <div class="actions">
        <a href="/api/scan.json">JSON</a>
        <a href="/api/scan.csv">CSV</a>
    </div>
    <table>
        <tr><th>Canal</th><th>RSSI</th><th>BSSID</th><th>ESSID</th><th>Primera vista</th><th>Ultima vista</th></tr>
        {% for net in networks %}
        <tr>
            <td>{{ net.channel }}</td>
            <td class="{{ net.rssi_class }}">{{ net.rssi }}</td>
            <td>{{ net.bssid }}</td>
            <td>{{ net.essid }}</td>
            <td>{{ net.first_seen }}</td>
            <td>{{ net.last_seen }}</td>
        </tr>
        {% endfor %}
    </table>
    <div class="footer">wifi-marauder-viewer v2.0</div>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Parsing
# ---------------------------------------------------------------------------

def parse_log(log_path: str) -> list[dict]:
    """
    Parsea el log de PuTTY y devuelve redes deduplicadas por BSSID.
    Cada red incluye: channel, rssi, bssid, essid, first_seen, last_seen.
    """
    networks: dict[str, dict] = {}

    try:
        with open(log_path, encoding="utf-8", errors="replace") as f:
            for line in f:
                match = LINE_RE.search(line.strip())
                if not match:
                    continue

                ch, rssi, bssid, essid = match.groups()
                bssid = bssid.lower()
                now_iso = datetime.now(timezone.utc).isoformat()

                if bssid in networks:
                    net = networks[bssid]
                    net["rssi"] = int(rssi)
                    net["last_seen"] = now_iso
                else:
                    networks[bssid] = {
                        "channel": int(ch),
                        "rssi": int(rssi),
                        "bssid": bssid,
                        "essid": essid.strip(),
                        "first_seen": now_iso,
                        "last_seen": now_iso,
                    }
    except FileNotFoundError:
        pass
    except OSError:
        pass

    return sorted(networks.values(), key=lambda n: n["rssi"], reverse=True)


def rssi_class(rssi: int) -> str:
    """Clase CSS segun calidad de senal."""
    if rssi >= -60:
        return "rssi-good"
    if rssi >= -80:
        return "rssi-mid"
    return "rssi-bad"


# ---------------------------------------------------------------------------
# Splunk HEC sender
# ---------------------------------------------------------------------------

def _splunk_verify() -> bool | str:
    """Comprueba el certificado de Splunk siempre, salvo que se pida lo contrario."""
    ca = os.environ.get("SPLUNK_HEC_CA", "").strip()
    if ca:
        return ca
    return os.environ.get("SPLUNK_HEC_INSECURE", "") != "1"


def send_to_splunk(networks: list[dict], hec_url: str, hec_token: str) -> None:
    """Envia eventos JSON a Splunk HEC si esta configurado."""
    if not hec_url or not hec_token:
        return

    import json
    import requests

    headers = {"Authorization": f"Splunk {hec_token}"}
    payload = "".join(
        json.dumps({
            "time": time.time(),
            "sourcetype": "wifi:marauder",
            "event": net,
        })
        for net in networks
    )

    try:
        requests.post(
            hec_url,
            data=payload,
            headers=headers,
            timeout=5,
            verify=_splunk_verify(),
        )
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Rutas
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    log_file = app.config["log_file"]
    refresh = app.config["refresh"]
    networks = parse_log(log_file)

    for net in networks:
        net["rssi_class"] = rssi_class(net["rssi"])

    return render_template_string(
        TEMPLATE,
        networks=networks,
        count=len(networks),
        log_file=log_file,
        refresh=refresh,
    )


@app.route("/api/scan.json")
def api_json():
    """API JSON para integracion con sec-dashboard, Splunk, scripts, etc."""
    log_file = app.config["log_file"]
    networks = parse_log(log_file)

    since = request.args.get("since", default=0, type=float)
    if since > 0:
        since_iso = datetime.fromtimestamp(since, tz=timezone.utc).isoformat()
        networks = [net for net in networks if net["last_seen"] > since_iso]

    hec_url = os.environ.get("SPLUNK_HEC_URL", "")
    hec_token = os.environ.get("SPLUNK_HEC_TOKEN", "")
    if hec_url and hec_token:
        send_to_splunk(networks, hec_url, hec_token)

    return jsonify({
        "scan_time": datetime.now(timezone.utc).isoformat(),
        "total_networks": len(networks),
        "networks": networks,
    })


@app.route("/api/scan.csv")
def api_csv():
    """Export CSV para import en Splunk (lookup) o sec-dashboard."""
    log_file = app.config["log_file"]
    networks = parse_log(log_file)

    output = io.StringIO()
    writer = csv.DictWriter(
        output,
        fieldnames=["channel", "rssi", "bssid", "essid", "first_seen", "last_seen"],
    )
    writer.writeheader()
    writer.writerows(networks)

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=wifi_scan.csv"},
    )


@app.route("/api/health")
def api_health():
    """Health check para monitoring."""
    log_file = app.config["log_file"]
    exists = os.path.exists(log_file)
    size = os.path.getsize(log_file) if exists else 0
    return jsonify({
        "status": "ok",
        "log_file": log_file,
        "log_exists": exists,
        "log_size_bytes": size,
    })


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="WiFi Marauder Viewer")
    parser.add_argument("--log", default=None, help="Ruta al log de PuTTY")
    parser.add_argument("--port", type=int, default=None, help="Puerto del servidor")
    parser.add_argument("--host", default=None, help="Host de binding")
    parser.add_argument("--refresh", type=int, default=None, help="Segundos entre refrescos")
    args = parser.parse_args()

    log_file = args.log or os.environ.get("MARAUDER_LOG_FILE", str(DEFAULT_LOG))
    port = args.port or int(os.environ.get("MARAUDER_PORT", "5000"))
    host = args.host or os.environ.get("MARAUDER_HOST", "127.0.0.1")
    refresh = args.refresh or int(os.environ.get("MARAUDER_REFRESH", "5"))

    log_dir = os.path.dirname(log_file)
    if log_dir:
        os.makedirs(log_dir, exist_ok=True)

    app.config["log_file"] = log_file
    app.config["refresh"] = refresh

    print(f"WiFi Marauder Viewer")
    print(f"  Log:   {log_file}")
    print(f"  Host:  {host}:{port}")
    print(f"  Splunk HEC: {'configurado' if os.environ.get('SPLUNK_HEC_URL') else 'no configurado'}")
    print(f"  Endpoints: / | /api/scan.json | /api/scan.csv | /api/health")

    app.run(host=host, port=port, debug=False)


if __name__ == "__main__":
    main()