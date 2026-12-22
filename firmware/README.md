# Firmware (ESPHome)

`plant-cam.yaml` runs on the AI-Thinker ESP32-CAM. It exposes over the ESPHome native API:

- Camera (stream on port 8080, still photo on port 8081, LAN only)
- `Plant Light` (BH1750, lux, every 60 s)
- `Pot 1/2/3 Moisture` (%, calibrated) and `Pot 1/2/3 Probe Voltage` (raw, for calibration)
- `Flash LED` (GPIO4), Wi-Fi signal, uptime, IP address

## First flash

1. Copy `secrets.example.yaml` to `secrets.yaml` and fill it in. Generate the API key with
   `openssl rand -base64 32`. Never commit `secrets.yaml`.
2. Plug the ESP32-CAM-MB into the PC (install the CH340 driver if Windows doesn't see it).
3. `esphome run plant-cam.yaml`. If upload fails, hold IO0, tap RST, release IO0, and retry.
4. Later updates go over Wi-Fi.

## Calibrating the soil probes

For each probe, read `Pot N Probe Voltage` with the probe in open air (dry) and in a glass of water up
to the line (wet). Put the two numbers into the `substitutions:` block at the top of the YAML and flash
again. Capacitive probes read lower voltage when wetter.

## Pins

| Pin | Use |
|---|---|
| GPIO26 / 27 | Camera control bus |
| GPIO14 / 15 | Sensor I2C bus (SDA / SCL) |
| GPIO4 | Flash LED |
| GPIO33 | Status LED |
| GPIO12 | Unused (boot strapping pin) |
| GPIO13 | Reserved for a future pump driver |
