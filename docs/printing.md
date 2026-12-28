# Print guide

All frame parts are PETG. The STLs in `stl/` are already in their print orientation. Don't use your
slicer's auto-orient: it flips the uprights.

## 1. Print the fit-test kit first

The test pieces in `stl/test-kit/` are cut from the same geometry as the real parts. Print them with
the real `coupler`, `bar_hanger`, `sensor_clip`, `camera_mount` and `camera_lid` (all small) before
committing to the long parts.

| Piece | Orientation | Supports |
|---|---|---|
| test_tenon | Open (rear) slot down, solid front face up | Off |
| test_socket | Block down, socket opening up | Off |
| test_crossbar | Front face down, valance flat on the bed | Off |
| test_cover | Flat face down, legs up | Off |

![Tenon seated in the socket](images/test-fit.png)

What to check:

1. test_tenon slides into test_socket snug, no play and no forcing, outside faces flush (0.15 mm clearance per side).
2. The #6 hole in the socket lines up with the pilot in the tenon. Drive a screw.
3. A 1/4"-20 nut drops into the slot in the socket block and the bolt threads in.
4. The coupler is a firm push fit into the plain end of test_tenon.
5. test_cover clicks into the rear slot and stays.
6. A light bar hangs from test_crossbar with the bar_hanger; the sensor_clip clips on.
7. The camera stack, USB plug, sensor wires and lid fit the camera box.

If a joint is too tight, change `FIT` (or the part's own clearance) in `light_frame.py`. Don't scale
parts in the slicer: that changes the outside sizes too. If everything is loose, check flow before
changing the design.

## 2. Frame parts

| Part | Orientation (as exported) | Supports |
|---|---|---|
| upright_lower/upper_left/right | Rear slot down, front face up | **Off.** The front wall bridges 21 mm inside the channel; supports there can't be removed |
| crossbar_segment | Front face down | Off |
| crossbar_end_left/right | Front face down | **Build plate only.** Adds one small pad under the 30 mm tenon, hidden in the elbow |
| elbow_left/right | Front face down | Off |
| foot_left/right | Sill plate down | Off |
| coupler, bar_hanger, sensor_clip | As exported | Off |
| camera_mount | Base plate back face down | Off |
| camera_lid | Outer face down | Off |
| cover_strip | Flat face down | Off |

Cover strips: print 7 at 240 mm and cut these lengths (mm). Crossbar: 151, 151, 136, 126, 59, 49.
Left upright: 213, 78, 57. Right upright: 213, 155.

## Watertight pot settings (PETG)

The pot walls and floor are only 2.0 mm thick. These settings slice to fully solid walls, corners and
floor in OrcaSlicer. The pot printed with them hasn't been leak-tested yet.

| Setting | Value |
|---|---|
| Layer height | 0.20 mm |
| Wall loops | 13 (the walls only fit about 5 lines; the rest fill the thick bottom corners, which otherwise get sparse infill) |
| Bottom / top layers | 6 / 5 |
| Flow | 5 to 6% above your calibrated value |
| Nozzle / bed | 255 / 85 °C |
| Part fan | 30 to 50%, off for the first 3 layers |
| Max volumetric speed | 8 mm³/s |
| Outer / inner wall speed | 40 / 60 mm/s |
| Internal solid infill / gap infill | 60 / 40 mm/s |
| First layer / first layer infill | 30 / 40 mm/s |
| Seam | Aligned, scarf joint on, staggered inner seams on |
| Seam gap | **0%**, with the percent sign. A bare `10` means 10 mm and leaves every wall loop short |

- Dry the filament first, about 65 °C for 4 to 6 h.
- Test each pot before use: fill it and leave it on a dry paper towel for 24 h.
- The first pot (0.24 mm layers, 5 walls) had a slight leak. A food-safe two-part epoxy coat inside the
  reservoir fixes a pot that leaks.
