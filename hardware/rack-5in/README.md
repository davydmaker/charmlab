# 5" rack parts

3D-printed parts of the charmlab 5" mini rack: structure, modules and accessories. All parts are original designs that follow the mounting standard of the [Mini Lab Rax 5" Server Rack](https://makerworld.com/en/models/2499872-mini-lab-rax-5-server-rack-5u), and are designed to fit modules made for that rack, and the other way around.

Pictures and a turning, exploding video of the assembled rack are in [docs/media/](../../docs/media/).

## Printing

- Filament: PETG.
- Every part fits a 180 x 180 mm bed without splitting.
- The files are already in print orientation.
- Parts marked "Measure first" hold a specific device. Check the device against the listed size before printing.
- 0.4 mm nozzle. Nozzle and bed temperatures from the filament maker. Add supports only where the slicer preview shows an unsupported overhang.

| Group | Parts | Layer | Walls | Top and bottom layers | Infill |
| --- | --- | --- | --- | --- | --- |
| Structure | Base, top, columns | 0.2 mm | 4 | 5 | 40%, gyroid |
| Top rails | Top rails | 0.2 mm | 4 | 5 | 40%, gyroid |
| Sides | Vented sides | 0.2 mm | 3 | 5 | 20% |
| Modules | Node, switch, fans, status panel, switch with status, blanks | 0.2 mm | 3 | 5 | 25%, gyroid |
| Holders | Charger holder, keyboard holder | 0.2 mm | 4 | 5 | 30%, gyroid |
| Small parts | Cable and ribbon clips, ribbon fold support, LED strip holder | 0.16 mm | 3 | 5 | 100% |

On the bed:

- 5 mm brim on the node, the switch, the switch with status, the keyboard holder and the clips. On modules, brim ears at the corners only, if the slicer has them. Remove the brim without leaving burrs on the front panel edges.
- Elephant foot compensation of 0.1 to 0.15 mm, depending on the printer.
- Smooth PEI: glue stick as a release layer. Textured PEI: as is. Clean the bed with isopropyl alcohol.
- Print the node and the switch alone or with room around them. Print all 10 clips together; with only a few, turn on the minimum layer time. Group the accent color parts to change filament once.

The parts listed below, without the options, weigh about 425 g as solid PETG: about 377 g in the main color and 48 g in the accent color (top rails, clips, ribbon parts, keyboard holder and LED strip holder). Real use is lower and comes from the slicer.

## Structure

| Part | File | Qty | Notes |
| --- | --- | --- | --- |
| Base, vented, with SSD cradle | [base-vented-ssd.stl](stl/structure/base-vented-ssd.stl) | 1 | Checked on an ORICO TCM2F-C3 enclosure (108.1 x 35 x 12 mm). The cradle takes an enclosure up to 109 x 36 mm, lying flat, connector to the right (front view), with room for an angled plug that sticks out 6.9 mm |
| Top, vented, with "charmlab" on the front chamfer | [top-vented-charmlab.stl](stl/structure/top-vented-charmlab.stl) | 1 | |
| Columns, 5U | [column-5u.stl](stl/structure/column-5u.stl) | 4 | |
| Sides, vented, 5U | [side-vented-5u.stl](stl/structure/side-vented-5u.stl) | 2 | |
| Top rails | [top-rail.stl](stl/structure/top-rail.stl) | 2 | Screwed to the top through the same holes as the handles |

Options:

| Part | File | Notes |
| --- | --- | --- |
| Base or top, vented | [base-vented.stl](stl/structure/base-vented.stl) | The top is the base flipped over |
| Base or top, solid | [base-solid.stl](stl/structure/base-solid.stl) | |
| Base, solid, with SSD cradle | [base-solid-ssd.stl](stl/structure/base-solid-ssd.stl) | |
| Columns, 6U | [column-6u.stl](stl/structure/column-6u.stl) | Use with 6U sides |
| Sides, vented, 6U | [side-vented-6u.stl](stl/structure/side-vented-6u.stl) | |
| Sides, solid, 5U and 6U | [side-solid-5u.stl](stl/structure/side-solid-5u.stl), [side-solid-6u.stl](stl/structure/side-solid-6u.stl) | |
| Handles, instead of the top rails | [handle.stl](stl/structure/handle.stl) | Same holes and screws; 16.25 mm tall, with a 9.5 mm grip opening |

## Modules

Front panels are 126 mm wide, 2 mm thick, with three mounting slots per U on each side (1U = 22.225 mm).

| Part | File | Qty | Notes |
| --- | --- | --- | --- |
| Node, 2U: ROCK Pi 4B+ with an AE002 heatsink and a 1.28" round display | [node-round-display.stl](stl/modules/node-round-display.stl) | 1 | Checked with a ROCK Pi 4B+ on an AE002 heatsink: 59.3 mm wide with the HDMI port, 32.5 mm tall, ports 2 mm past the heatsink; and a GC9A01 1.28" display board of 36.5 x 44.5 mm with the glass 1.8 mm over the board. The ports sit 17.5 mm behind the front face, so an up-angled USB-A ribbon plug (8 mm out of the port, 17 mm bend above the ports) turns back inside the rack. A honeycomb front covers the ribbon, with openings for Ethernet (21 x 37 mm) and for the two USB 2.0 ports (22 x 37 mm), tall enough for a finger to reach the latch of the cable or a short USB receiver from below |
| Switch, 2U: TP-Link TL-SG105E | [switch-tl-sg105e.stl](stl/modules/switch-tl-sg105e.stl) | 1 | Checked on a TL-SG105E: 100 x 99 x 25 mm, no feet. Fits a body up to 100.8 mm wide and 25.2 mm tall |
| Fans, 2U: two 40 x 40 x 10 mm fans | [fans-2x40.stl](stl/modules/fans-2x40.stl) | 1 | Holes 32 mm apart, 5.3 mm wide for what comes with a Noctua NF-A4x10: the NA-AV3 rubber mounts, quieter, or the fan screws (5 mm thread, 10 mm long). Printed and tested with both fans running |
| Status panel, 1U: 2.25" strip display, 5 mm RGB LED and one button | [status-panel.stl](stl/modules/status-panel.stl) | 1 | Checked with an ST7789P3 2.25" 76x284 board: 73.1 x 21.1 mm, 4 mm thick with the display case. The rail on the pin end overlaps the board by 0.3 mm, clear of the solder holes 0.9 mm from the end. The 5 mm LED (6 mm flange) goes in a 5.3 mm sleeve, and the ESP32-C3 SuperMini (18.2 mm wide, 24.1 mm with the USB-C) lies in its tray with the USB-C end open for the cable plug |

Options:

| Part | File | Notes |
| --- | --- | --- |
| Switch with the status panel above it | [switch-tl-sg105e-with-status.stl](stl/modules/switch-tl-sg105e-with-status.stl) | Pair with a 1U blank |
| Blank, 1U and 2U | [blank-1u.stl](stl/modules/blank-1u.stl), [blank-2u.stl](stl/modules/blank-2u.stl) | |

## Accessories

| Part | File | Qty | Notes |
| --- | --- | --- | --- |
| Charger holder, at the back, with a window for the power cables | [charger-holder.stl](stl/accessories/charger-holder.stl) | 1 | Checked with a UGREEN X765 (100 W): 88.2 x 81 x 33.5 mm with its feet. The charger stands with the feet toward the rack, the USB-C ports at the bottom and the ports facing the window side. Straight plugs need 37 to 55 mm before the cable bends, so each cable makes a wide loop outside, up to the keyboard holder, and goes in through the window. The bar between the two openings takes a hook-and-loop strap |
| Cable clips, 7 mm, upright | [cable-clip-7.stl](stl/accessories/cable-clip-7.stl) | 2 | Printed and tested with two 3.5 mm fan cables side by side |
| Cable clips, 7 mm, flat | [cable-clip-7-flat.stl](stl/accessories/cable-clip-7-flat.stl) | 2 | The ring holds a 6 mm Cat6. For cables from 5.5 to 7 mm thick |
| Cable clips, 5 mm, upright | [cable-clip-5.stl](stl/accessories/cable-clip-5.stl) | 1 | Same ring, for a cable that goes up the side |
| Cable clips, 5 mm, flat | [cable-clip-5-flat.stl](stl/accessories/cable-clip-5-flat.stl) | 2 | The ring holds a 3.9 mm cable. For cables from 3.8 to 5 mm thick; a thinner one slips out |
| Cable clip, 4 mm, flat | [cable-clip-4-flat.stl](stl/accessories/cable-clip-4-flat.stl) | 1 | For the 3.2 mm power cable of the switch; cables from 3 to 4 mm thick |
| Ribbon clips, upright | [ribbon-clip.stl](stl/accessories/ribbon-clip.stl) | 2 | Checked with an ADT-Link ribbon (9 x 2 mm) |
| Ribbon fold support | [ribbon-fold-support.stl](stl/accessories/ribbon-fold-support.stl) | 1 | Checked with an ADT-Link ribbon (9 x 2 mm) |
| Keyboard holder, outside the left side | [keyboard-holder.stl](stl/accessories/keyboard-holder.stl) | 1 | Checked with an MK01 keyboard (139 x 77 x 15 mm). It stands with the receiver end down, so the charging port and the power switch stay on top. Printed and tested |
| LED strip holder, under the middle of the top | [led-strip-holder.stl](stl/accessories/led-strip-holder.stl) | 1 | For a 10 mm WS2812B strip, 6 LEDs. Stick the strip under it, LEDs down; the input end is the one opposite the engraved arrow, on the right (front view). Its pins press into the top honeycomb |

Option: [ribbon-clip-flat.stl](stl/accessories/ribbon-clip-flat.stl), for a ribbon running horizontally.

## Hardware

| Item | Qty |
| --- | --- |
| M3 x 8 mm button head screws (8 for the structure, 4 per module, 4 for the top rails, 4 for the feet) | 36 |
| M3 brass heat-set inserts, 4.6 x 5.7 mm | 36 |
| M2.5 x 8 countersunk screws for the heatsink, in its two front holes (the back holes keep only about 1 mm of thread below the standoffs) | 2 |
| Conical rubber feet, 11 mm, 6 mm tall, with a 3.5 mm hole and a washer recessed 2.5 mm | 4 |

## Assembly notes

- Feet: put an insert in each of the 4 holes under the base corners, rest the wide face of the rubber foot on the base and fasten it with an M3 x 8 screw through the washer recess, without squashing the rubber.
- Clips and ribbon parts: press the pins into the side honeycomb holes. If they are loose, add a drop of hot glue on each pin. On solid sides, sand the pins off and use 12 mm VHB tape.
- Node display: it goes in from the back of the node panel, with its 4 holes on the pins, before the node is screwed in. If it is loose, add a drop of hot glue on each pin.

## Assembly data

[assembly.json](assembly.json) places every printed part of the rack in one frame (millimeters, +Y up, +Z to the front): the STL file, a 4 x 4 column-major matrix from the file to the rack, the color and the direction the part moves in an exploded view. The 3D viewer of the docs site reads it.

## Credits

- Mounting standard (U height, module panels and slots, column, base and side interfaces): [Mini Lab Rax 5" Server Rack](https://makerworld.com/en/models/2499872-mini-lab-rax-5-server-rack-5u) by mklements. No files from that model are included here.
- Lettering on the named top: Press Start 2P by CodeMan38, SIL Open Font License 1.1.

## License

The files in this folder are licensed under [CC BY-SA 4.0](LICENSE).
