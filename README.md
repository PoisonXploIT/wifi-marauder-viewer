# WiFi Marauder Viewer

Real-time web visualization for WiFi scans from M5StickC Marauder firmware. Serial data capture + Flask dashboard for wireless monitoring.

![Python](https://img.shields.io/badge/Python-3.x-3776AB?style=flat&logo=python) ![Flask](https://img.shields.io/badge/Flask-3.x-000000?style=flat&logo=flask) ![License](https://img.shields.io/badge/License-MIT-green)

Este proyecto permite visualizar en tiempo real, desde una interfaz web, los resultados del escaneo WiFi realizado por un dispositivo **M5StickC** con el firmware **WiFi Marauder**.

Los datos se recogen mediante **conexion serial** (PuTTY), se guardan en un archivo de log y se muestran en tiempo real en una pagina web usando **Python + Flask**.

## Features

- Real-time WiFi scan visualization on a web dashboard
- Serial data capture from M5StickC Marauder firmware
- Flask-based web interface accessible from any device on the network
- Log file persistence for post-scan analysis
- Lightweight -- runs on Raspberry Pi or any Python-capable device

## Architecture

```
M5StickC (Marauder FW) --> Serial/USB --> PuTTY log file --> Flask --> Web Dashboard
```

## Requirements

- Python 3.x
- Flask
- M5StickC with WiFi Marauder firmware
- USB serial connection

## Installation

```bash
# Clone
git clone https://github.com/PoisonXploIT/wifi-marauder-viewer.git
cd wifi-marauder-viewer

# Install dependencies
pip install flask

# Run
python app.py
```

Open `http://localhost:5000` in your browser.

## Usage

1. Connect M5StickC via USB
2. Open PuTTY and configure serial connection (baud rate: 115200)
3. Enable session logging to a file
4. Start WiFi scan on Marauder firmware
5. Launch the Flask viewer
6. Monitor scans in real-time on the web dashboard

## Hardware

- M5StickC (or M5StickC Plus)
- WiFi Marauder firmware ([ESP32Marauder](https://github.com/justcallmekoko/ESP32Marauder))
- USB cable for serial connection

## License

MIT License -- see [LICENSE](LICENSE) for details.
