# Wiring and assembly

![Wiring schematic](images/wiring.png)

## Connections

Everything runs on the ESP32-CAM's 3.3 V. The light sensor and the ADC share one I2C bus.

| ESP32-CAM pin | Goes to |
|---|---|
| 3V3 (not VCC) | ADS1115 VDD, BH1750 VCC, the three soil sensors' VCC |
| GND | Every GND, plus ADS1115 ADDR (sets address 0x48) |
| IO14 | SDA on the ADS1115 and BH1750 |
| IO15 | SCL on the ADS1115 and BH1750 |

| Soil sensor | ADS1115 input |
|---|---|
| Pot 1 AOUT | A0 |
| Pot 2 AOUT | A1 |
| Pot 3 AOUT | A2 |
| (spare) | A3 |

- Solder the four ESP32-CAM wires to the tops of its header pins.
- Leave GPIO12 unconnected (boot pin). GPIO13 is kept free for a future pump driver.
- BH1750 ADDR is left open (address 0x23). ADS1115 ALRT is not used.
- At boot the firmware scans the bus and should log 0x23 and 0x48.
- The grow lights are on the Kasa HS103. There are no wires from the lights to the ESP32.

## Where things go

- **Camera box**: on the inner face of the left upright, in its flush pocket, two #6 x 3/8" flat-head screws.
  Fit the screws before plugging in the USB cable. The board lies with its USB end toward the glass.
  The plug and cable leave through the back wall; the 4-wire sensor bundle lays into the notch beside it.
  Fold the camera flat against the board before closing the lid.
- **ADS1115 and splices**: inside the left upright's cable channel, low down near the pots. WAGO 221-413s
  lie flat against the inside of the front wall (18.8 mm wide in a 21.2 mm channel; two can stack). Keep
  them clear of the screw tips 17.5 mm from each segment end. Make the connections and close the levers
  before sliding them in. Use 24 AWG or heavier wire, or fold thinner leads back on themselves.
- **BH1750**: on the sensor clip on the crossbar, tilted 45 degrees toward the glass. Slide the board in from
  the open end until it stops, wire end last. Press the four wires into the channel on the clip's open side:
  down the post, back along the cap, then into the crossbar's rear slot. Do this before snapping the clip on.
- **Soil probes**: one per pot, pushed in only to the marked line. Seal the electronics at the top first.
  Extend the probe leads with 3-conductor wire to the ADS1115.

## Frame assembly order

1. Join each upright: lower and upper segments with a coupler, #6 screws into the pilots.
2. Join the crossbar: end, segment, segment, end, with couplers between.
3. Fit the feet to the lower uprights and the elbows to the upper uprights and crossbar ends.
4. Hang the two light bars from the crossbar with the four bar hangers; clip on the BH1750.
5. Stand the frame on the sill between the jambs. Put a felt pad on each jack bolt head and turn the
   bolts out until the frame is snug.
6. Mount the camera box, run the cables, then snap the cover strips over the rear slots.
