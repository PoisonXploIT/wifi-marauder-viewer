# WiFi Marauder Viewer

> ## Proyecto fusionado
>
> Este proyecto se ha unificado con [Spectra](https://github.com/PoisonXploIT/spectra).
> No se aceptan nuevas funciones aqui; el desarrollo continua en el repo unificado.
>
> - Instalacion: desde el repo de Spectra (`git clone https://github.com/PoisonXploIT/spectra.git` y `pip install ".[web]"`)
> - El parser de WiFi Marauder sigue mantenido alli (Fase 1 del plan unificado).

Dashboard web para visualizar escaneos WiFi capturados con M5StickC + firmware Marauder.

Parsea el log serial generado por PuTTY, deduplica redes por BSSID y ofrece API JSON/CSV para integracion con sec-dashboard o Splunk.

## Requisitos

- Python 3.10+
- M5StickC con firmware Marauder (o ESP32 Marauder)
- PuTTY en modo serial guardando log en `logs/wifi_scan_marauder.log`

```bash
pip install -r requirements.txt
```

## Uso

```bash
python app.py
```

Abrir http://127.0.0.1:5000

### Argumentos

```bash
python app.py --log /ruta/log.log --port 8080 --host 0.0.0.0 --refresh 3
```

### Variables de entorno

| Variable | Default | Descripcion |
|----------|---------|-------------|
| `MARAUDER_LOG_FILE` | `logs/wifi_scan_marauder.log` | Ruta al log de PuTTY |
| `MARAUDER_PORT` | `5000` | Puerto del servidor |
| `MARAUDER_HOST` | `127.0.0.1` | Host de binding |
| `MARAUDER_REFRESH` | `5` | Segundos entre refrescos |
| `SPLUNK_HEC_URL` | (vacío) | URL del Splunk HEC |
| `SPLUNK_HEC_TOKEN` | (vacío) | Token del HEC de Splunk |

## Endpoints

| Ruta | Descripcion |
|------|-------------|
| `/` | Dashboard HTML con tabla de redes |
| `/api/scan.json` | API JSON con redes detectadas |
| `/api/scan.csv` | Export CSV |
| `/api/health` | Health check |

## Integracion con Splunk

### Opcion 1: Splunk HEC directo

Configurar las variables de entorno y arrancar:

```bash
export SPLUNK_HEC_URL=https://127.0.0.1:8088/services/collector
export SPLUNK_HEC_TOKEN=tu-token-aqui
python app.py
```

Cada peticion a `/api/scan.json` enviara los eventos a Splunk con sourcetype `wifi:marauder`.

### Opcion 2: CSV import

```bash
curl http://127.0.0.1:5000/api/scan.csv > wifi_scan.csv
```

Importar como lookup o indexed input en Splunk.

### Opcion 3: REST API polling desde sec-dashboard

```bash
curl http://127.0.0.1:5000/api/scan.json
```

Respuesta:

```json
{
  "scan_time": "2026-06-26T18:00:00+00:00",
  "total_networks": 2,
  "networks": [
    {
      "channel": 6,
      "rssi": -73,
      "bssid": "d4:f8:29:a7:17:b0",
      "essid": "MiFibra-17B0",
      "first_seen": "2026-06-26T17:55:01+00:00",
      "last_seen": "2026-06-26T18:00:00+00:00"
    }
  ]
}
```

## Vista previa

```
Canal | RSSI | BSSID              | ESSID          | Primera vista | Ultima vista
------|------|--------------------|----------------|---------------|-------------
   6  | -73  | d4:f8:29:a7:17:b0  | MiFibra-17B0   | 17:55:01      | 18:00:00
   7  | -85  | 4c:ab:fb:33:54:b7  | MOVISTAR_9C29  | 17:55:03      | 18:00:00
```

## Licencia

MIT