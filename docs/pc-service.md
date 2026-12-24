# PC service spec

Runs on an always-on Windows PC on the same network. This is the original spec.
It is built in [pc-service/](../pc-service/README.md); where the two differ, that README is right (for example, the
lights are now limited to 07:00 to 20:00).

1. **Logging.** Connect to the ESP32-CAM with aioesphomeapi (API key from `secrets.yaml`). Log every reading to SQLite.
2. **Light control.** The grow lights are on a Kasa HS103 (python-kasa, fixed IP; newer Kasa firmware
   needs the Kasa account login). Integrate lux into a running daily light integral (DLI), estimating PPFD
   at about 0.018 µmol/m²/s per lux for the 5000K LEDs and about 0.0185 for sunlight. Top up with the grow
   lights to reach about 12 mol/m²/day by the end of the photoperiod.
   Hard limits: total light (sun plus LED) no more than 13 h/day, because spinach bolts once days pass
   about 14 h, and lights never on between 21:00 and 06:00.
3. **Watering.** Self-watering pots, no pump. When a pot's moisture drops below a threshold (start at
   30%, configurable), create one Todoist task "Refill pot N". No duplicates while one is open.
4. **Daily review.** One photo a day at a fixed time with the flash LED at a fixed level, sent with the
   day's readings to the Claude API (Haiku) for a short plant health note. Anything actionable becomes a
   Todoist task.

Thresholds, times and IP addresses live in one config file. The service starts as a Windows scheduled
task at boot.
