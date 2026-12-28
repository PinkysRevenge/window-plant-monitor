# Window Plant Monitor

A 3D-printed grow-light frame and plant monitor for growing spinach on an indoor windowsill in Denver.
An ESP32-CAM watches three self-watering pots and logs light and soil moisture. An always-on Windows PC
turns the grow lights on when the window doesn't give enough light, creates a Todoist task when a pot
needs a refill, and sends one photo a day to Claude for a short plant health check.

![Light frame on the sill](docs/images/frame.png)

## How it works

| Piece | Job |
|---|---|
| Printed light frame | Press-fits between the window jambs. Holds two 1 ft T5 LED bars 11 in above the soil, the camera and the light sensor. Cables run inside the uprights and crossbar. |
| ESP32-CAM (AI-Thinker on an ESP32-CAM-MB) | Runs ESPHome. Streams the camera and reports light (BH1750) and soil moisture (3 capacitive probes through an ADS1115). |
| Kasa HS103 smart plug | Switches the grow lights. Controlled locally from the PC. |
| PC service (Python) | Logs readings, tracks the daily light integral, tops up with the grow lights, caps total light at 13 h/day so the spinach doesn't bolt, makes Todoist tasks, runs the daily photo review. |
| Self-watering pots | Printed (Printables model 57885, linked below). No pump. A drying pot becomes a "Refill pot N" task. |

## Repository layout

```
cad/src/light_frame.py      parametric frame model (build123d), every printed part
cad/src/test_kit.py         short fit-test coupons cut from the same geometry
cad/checks/                 geometry checks: flush joints, camera sight lines, fits, holes
stl/frame/                  print-ready STLs, already in print orientation
stl/test-kit/               fit-test coupons
step/                       full assembly STEP
firmware/plant-cam.yaml     ESPHome config (camera + sensors)
docs/                       parts list, print guide, wiring and assembly, PC service spec
pc-service/                 Python service: logging, light control, tasks, daily photo review
```

## Start here

1. [Parts list](docs/parts-list.md)
2. [Print guide](docs/printing.md), starting with the fit-test kit
3. [Wiring and assembly](docs/wiring-and-assembly.md)
4. [Firmware setup](firmware/README.md)
5. [PC service setup](pc-service/README.md)

## Status

- Frame, camera box and test kit: designed, printed and installed in one window
- Firmware: running, with the camera, light sensor and one of three soil probes connected
- PC service: built, see [pc-service/](pc-service/README.md)

## Editing the model

The model is Python. With [text-to-cad](https://github.com/earthtojake/text-to-cad) installed
(`uv tool install cad`), run `cad server start`, then `cad run cad/src/light_frame.py`. Site dimensions
(sill width and depth, pot size, light height) are constants near the top of `light_frame.py`.
The scripts in `cad/checks/` rerun the fit and sight-line checks after a change.

## License

MIT. The self-watering pot is someone else's design and is linked, not included.
