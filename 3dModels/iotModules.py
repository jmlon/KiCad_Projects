"""Parametric 3D models for IoT breakout modules composed of a PCB and pin headers."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Literal

from build123d import (
    Align,
    Box,
    BuildPart,
    BuildSketch,
    Color,
    Compound,
    Cylinder,
    Location,
    Locations,
    Mode,
    Plane,
    Shape,
    Text,
    export_step,
    extrude,
)

import common
from pcb import ColorSpec, module_pcb
from pinHeaders import (
    PLASTIC_COLOR as HEADER_PLASTIC_COLOR,
)
from pinHeaders import (
    TIN_PIN_COLOR,
    angled_male_pin_header,
    male_pin_header,
)
from usbConnectors import (
    MICRO_USB_FRONT_LEG_PITCH,
    MICRO_USB_FRONT_LEG_Y,
    MICRO_USB_REAR_LEG_PITCH,
    MICRO_USB_SHELL_D,
    MICRO_USB_WALL_THICK,
    MINI_USB_PEG_DIST,
    MINI_USB_PEG_Y,
    micro_usb,
    mini_usb,
    usb_c,
)

FtdiUsbType = Literal["mini", "micro", "usb-c", "mini-usb", "micro-usb"]

SILKSCREEN_COLOR = Color(0.95, 0.95, 0.93)
IC_BODY_COLOR = Color(0.12, 0.12, 0.13)
IC_MARKING_COLOR = Color(0.75, 0.75, 0.78)
SHELL_COLOR = Color(0.76, 0.78, 0.80)
MLCC_BODY_COLOR = Color(0.68, 0.48, 0.30)
RESISTOR_BODY_COLOR = Color(0.14, 0.14, 0.16)

STEP_MODELS_DIR = Path(__file__).resolve().parent / "stepModels"


def iot_module(
    name: str,
    pcb_width: float,
    pcb_length: float,
    pins_per_row: int,
    header_rows: Literal[1, 2] = 1,
    pcb_thickness: float = common.pcb_width_16,
    pcb_color: ColorSpec = "green",
    header_color: ColorSpec = "black",
    edge_offset: float = 1.5,
    row_spacing: float | None = None,
    corner_radius: float = 0.0,
    export: bool = False,
) -> Compound:
    """Compose a rectangular IoT breakout module from a PCB and 1 or 2 pin headers.

    Pin 1 of the first header row is at `(X=0, Y=0, Z=0)` where `Z=0` is the
    bottom of the pin header insulator (top of a mating female socket or
    carrier PCB). Each male header is oriented with its 5.7 mm mating posts
    pointing downward (`Z < 0`) and its 3.0 mm solder tails passing upward
    through the module PCB (`Z = 2.5 .. 2.5 + pcb_thickness`).

    Args:
        name: Module name (also used as the STEP file stem when exporting).
        pcb_width: PCB dimension along X (parallel to the header row) in mm.
        pcb_length: PCB dimension along Y in mm.
        pins_per_row: Number of pins per header row.
        header_rows: Number of parallel single-row headers (`1` or `2`).
        pcb_thickness: PCB thickness in mm (default: `common.pcb_width_16`).
        pcb_color: PCB solder-mask color (default: `"green"`).
        header_color: Pin header insulator color (default: `"black"`).
        edge_offset: Distance from the PCB near edge to row 1 pin centers in mm.
        row_spacing: Center-to-center Y spacing between rows when
            `header_rows == 2` (default: `pcb_length - 2 * edge_offset`).
        corner_radius: Optional PCB corner fillet radius in mm.
        export: When True, exports `./stepModels/{name}.step`.

    Returns:
        A `Compound` containing the PCB and pin header(s).
    """
    if header_rows not in (1, 2):
        raise ValueError(f"header_rows must be 1 or 2, got {header_rows}")

    pitch = common.male_pin_pitch
    ins_height = common.male_pin_insulation_height

    pin_center_x = (pins_per_row - 1) * pitch / 2
    pcb_center_x = pin_center_x
    pcb_center_y = pcb_length / 2 - edge_offset

    if header_rows == 1:
        row_y_positions = [0.0]
    else:
        spacing = (
            row_spacing
            if row_spacing is not None
            else pcb_length - 2 * edge_offset
        )
        if spacing <= 0:
            raise ValueError(f"row_spacing must be > 0, got {spacing}")
        row_y_positions = [0.0, spacing]

    hole_diameter = common.female_solder_hole_diameter
    holes = [
        (i * pitch - pcb_center_x, y_row - pcb_center_y, hole_diameter)
        for y_row in row_y_positions
        for i in range(pins_per_row)
    ]

    board = module_pcb(
        width=pcb_width,
        length=pcb_length,
        thickness=pcb_thickness,
        color=pcb_color,
        corner_radius=corner_radius,
        holes=holes,
        name="PCB",
    ).moved(Location((pcb_center_x, pcb_center_y, ins_height)))

    base_header = male_pin_header(
        pins=pins_per_row,
        rows=1,
        color=header_color,
    )

    # Flip each header 180 deg around X so the insulator stays at Z=[0, 2.5],
    # the 3.0 mm solder tails pass upward through the PCB, and the 5.7 mm
    # mating pins point downward below Z=0.
    headers = []
    for idx, y_row in enumerate(row_y_positions, start=1):
        hdr = base_header.moved(Location((0, y_row, ins_height), (180, 0, 0)))
        hdr.label = f"PinHeader_{idx}" if header_rows == 2 else "PinHeader"
        headers.append(hdr)

    model = Compound(children=[board, *headers], label=name)

    if export:
        STEP_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        export_step(model, str(STEP_MODELS_DIR / f"{name}.step"))

    return model


def bmp180(
    pcb_color: ColorSpec = "purple",
    header_color: ColorSpec = "black",
    export: bool = False,
) -> Compound:
    """Create a BMP180 (GY-68) pressure sensor breakout module.

    Composed of a 10.3 x 13.0 x 1.6 mm PCB and a 4-pin male header along the
    short (10.3 mm) edge.

    Args:
        pcb_color: PCB solder-mask color (default: `"purple"`).
        header_color: Pin header insulator color (default: `"black"`).
        export: When True, exports `./stepModels/BMP180.step`.

    Returns:
        A `Compound` representing the BMP180 module.
    """
    return iot_module(
        name="BMP180",
        pcb_width=10.3,
        pcb_length=13.0,
        pins_per_row=4,
        header_rows=1,
        pcb_thickness=common.pcb_width_16,
        pcb_color=pcb_color,
        header_color=header_color,
        export=export,
    )


def _build_pin_labels(
    labels: tuple[str, ...],
    pitch: float,
    y_start: float,
    z_top: float,
    font_size: float = 1.35,
    thickness: float = 0.08,
) -> Compound:
    """Build raised white silkscreen labels aligned with each pin along +X."""
    label_parts: list[Shape] = []
    for idx, text in enumerate(labels):
        with BuildPart() as text_builder:
            with BuildSketch(Plane.XY):
                Text(text, font_size=font_size, align=(Align.MIN, Align.CENTER))
            extrude(amount=thickness)
        assert text_builder.part is not None
        part = text_builder.part.moved(
            Location((idx * pitch, y_start, z_top), (0, 0, -90))
        )
        part.color = SILKSCREEN_COLOR
        part.label = f"Label_{text}"
        label_parts.append(part)

    labels_compound = Compound(children=label_parts, label="PinLabels")
    labels_compound.color = SILKSCREEN_COLOR
    return labels_compound


def _build_ft232rl_ic(center_x: float, center_y: float, z_top: float) -> Compound:
    """Build an SSOP-28 FT232RL IC package with gull-wing leads and marking."""
    body_w = 5.3
    body_l = 10.2
    body_h = 1.75
    standoff = 0.1
    lead_span = 7.8
    lead_pitch = 0.65
    leads_per_side = 14
    lead_w = 0.28
    lead_h = 0.22
    lead_len = (lead_span - body_w) / 2

    with (
        BuildPart() as body_builder,
        Locations((center_x, center_y, z_top + standoff)),
    ):
        Box(
            body_w,
            body_l,
            body_h,
            align=(Align.CENTER, Align.CENTER, Align.MIN),
        )
    assert body_builder.part is not None
    body = body_builder.part
    body.color = IC_BODY_COLOR
    body.label = "IC_Body"

    y_first = center_y - (leads_per_side - 1) * lead_pitch / 2
    lead_locations = [
        (
            center_x + side * (body_w / 2 + lead_len / 2),
            y_first + i * lead_pitch,
            z_top,
        )
        for side in (-1, 1)
        for i in range(leads_per_side)
    ]
    with BuildPart() as leads_builder, Locations(lead_locations):
        Box(
            lead_len + 0.2,
            lead_w,
            lead_h,
            align=(Align.CENTER, Align.CENTER, Align.MIN),
        )
    assert leads_builder.part is not None
    leads = leads_builder.part
    leads.color = TIN_PIN_COLOR
    leads.label = "IC_Leads"

    with BuildPart() as mark_builder:
        with BuildSketch(Plane.XY):
            Text("FT232RL", font_size=1.6, align=(Align.CENTER, Align.CENTER))
        extrude(amount=0.06)
    assert mark_builder.part is not None
    marking = mark_builder.part.moved(
        Location((center_x, center_y, z_top + standoff + body_h), (0, 0, -90))
    )
    marking.color = IC_MARKING_COLOR
    marking.label = "IC_Marking"

    return Compound(children=[body, leads, marking], label="FT232RL")


def ftdi(
    pcb_color: ColorSpec = "red",
    header_color: ColorSpec = "black",
    usb_connector: FtdiUsbType = "mini",
    export: bool = False,
) -> Compound:
    """Create an FTDI FT232RL USB-to-TTL serial breakout module.

    Composed of a `19.0 x 36.4 x 1.6 mm` PCB, a 1x6 right-angle (angled)
    male pin header (`DTR`, `RX`, `TX`, `Vcc`, `CTS`, `GND`), silkscreen pin
    labels, a 3-pin 3.3V/5V voltage selector jumper with shunt, an FT232RL
    SSOP-28 IC, 2x9 side breakout holes, and a selectable USB receptacle
    (`mini`, `micro`, or `usb-c`) on the opposite short edge.

    Coordinate convention:
    - Pin 1 (`DTR`) solder tail enters the PCB at `(X=0, Y=0)`.
    - Header pins step along `+X` by `2.54 mm` (`DTR`, `RX`, `TX`, `Vcc`,
      `CTS`, `GND`), with the 90-degree bent mating pins extending along `+Y`.
    - Bottom of the PCB rests on `Z=0`, top at `Z=1.6 mm`.
    - The USB receptacle sits on top of the PCB at the `-Y` edge with its
      mating opening facing `-Y`.

    Args:
        pcb_color: PCB solder-mask color (default: `"red"`).
        header_color: Pin header insulator color (default: `"black"`).
        usb_connector: USB receptacle type: `"mini"` / `"mini-usb"` (default),
            `"micro"` / `"micro-usb"`, or `"usb-c"`.
        export: When True, exports `./stepModels/FTDI_<USB>.step`.

    Returns:
        A `Compound` representing the FTDI FT232RL module.
    """
    usb_key = usb_connector.strip().lower()
    if usb_key in ("mini", "mini-usb"):
        usb_kind = "mini"
        usb_label = "Mini_USB"
    elif usb_key in ("micro", "micro-usb"):
        usb_kind = "micro"
        usb_label = "Micro_USB"
    elif usb_key == "usb-c":
        usb_kind = "usb-c"
        usb_label = "USB_C"
    else:
        raise ValueError(
            f"Unsupported usb_connector {usb_connector!r}; "
            "expected 'mini', 'micro', or 'usb-c'."
        )

    pcb_width = 19.0
    pcb_length = 36.4
    pcb_thickness = common.pcb_width_16
    pitch = common.male_pin_pitch
    pin_labels = ("DTR", "RX", "TX", "Vcc", "CTS", "GND")
    num_pins = len(pin_labels)

    pcb_center_x = (num_pins - 1) * pitch / 2  # 6.35 mm
    # Align PCB +Y edge flush with the outer face of the angled header insulator
    # (bend_clearance 1.5 + ins_depth 2.5 = 4.0 mm from solder tails at Y=0).
    pcb_y_max = 1.5 + common.male_pin_insulation_height  # 4.0 mm
    pcb_y_min = pcb_y_max - pcb_length  # -32.4 mm
    pcb_center_y = (pcb_y_min + pcb_y_max) / 2  # -14.2 mm
    z_top = pcb_thickness

    usb_overhang = 0.8
    usb_y_front = pcb_y_min - usb_overhang  # -33.2 mm

    jumper_y = -5.2
    jumper_x0 = 1.27  # 3 pins on the DTR/RX/TX side, clear of side holes

    # Collect through-holes (relative to PCB center)
    hole_dia = common.female_solder_hole_diameter
    holes: list[tuple[float, float, float]] = [
        # 1x6 angled header holes
        (i * pitch - pcb_center_x, 0.0 - pcb_center_y, hole_dia)
        for i in range(num_pins)
    ]
    # 3-pin voltage selector jumper holes
    holes.extend(
        (jumper_x0 + i * pitch - pcb_center_x, jumper_y - pcb_center_y, hole_dia)
        for i in range(3)
    )
    # 2x9 side breakout pads at 15.24 mm (0.6") row spacing
    side_x_offsets = (-7.62, 7.62)
    holes.extend(
        (sx, (-2.0 - k * pitch) - pcb_center_y, hole_dia)
        for sx in side_x_offsets
        for k in range(9)
    )
    # USB mounting/locating holes (when required by the connector)
    if usb_kind == "mini":
        peg_y_rel = (usb_y_front + MINI_USB_PEG_Y) - pcb_center_y
        holes.extend(
            (side * MINI_USB_PEG_DIST / 2, peg_y_rel, 0.85) for side in (-1, 1)
        )
    elif usb_kind == "micro":
        front_leg_y_rel = (usb_y_front + MICRO_USB_FRONT_LEG_Y) - pcb_center_y
        rear_leg_y_rel = (
            usb_y_front + MICRO_USB_SHELL_D - MICRO_USB_WALL_THICK / 2
        ) - pcb_center_y
        holes.extend(
            (side * MICRO_USB_FRONT_LEG_PITCH / 2, front_leg_y_rel, 0.95)
            for side in (-1, 1)
        )
        holes.extend(
            (side * MICRO_USB_REAR_LEG_PITCH / 2, rear_leg_y_rel, 0.75)
            for side in (-1, 1)
        )

    board = module_pcb(
        width=pcb_width,
        length=pcb_length,
        thickness=pcb_thickness,
        color=pcb_color,
        holes=holes,
        name="PCB",
    ).moved(Location((pcb_center_x, pcb_center_y, 0.0)))

    header = angled_male_pin_header(
        pins=num_pins,
        rows=1,
        color=header_color,
    ).moved(Location((0.0, 0.0, z_top)))
    header.label = "PinHeader"

    labels = _build_pin_labels(
        labels=pin_labels,
        pitch=pitch,
        y_start=-1.0,
        z_top=z_top,
    )

    # 3-pin 3.3V/5V voltage selector header + shunt cap
    jumper_hdr = male_pin_header(
        pins=3,
        rows=1,
        color=header_color,
    ).moved(Location((jumper_x0, jumper_y, z_top)))
    jumper_hdr.label = "JumperHeader"

    with (
        BuildPart() as shunt_builder,
        Locations(
            (
                jumper_x0 + 1.5 * pitch,
                jumper_y,
                z_top + common.male_pin_insulation_height,
            )
        ),
    ):
        Box(
            2 * pitch,
            common.male_pin_insulation_width,
            5.8,
            align=(Align.CENTER, Align.CENTER, Align.MIN),
        )
    assert shunt_builder.part is not None
    shunt = shunt_builder.part
    shunt.color = HEADER_PLASTIC_COLOR
    shunt.label = "JumperShunt"

    voltage_jumper = Compound(
        children=[jumper_hdr, shunt], label="VoltageJumper"
    )

    ic = _build_ft232rl_ic(center_x=pcb_center_x, center_y=-14.5, z_top=z_top)

    if usb_kind == "mini":
        usb_base = mini_usb()
    elif usb_kind == "micro":
        usb_base = micro_usb()
    else:
        usb_base = usb_c()
    usb = usb_base.moved(Location((pcb_center_x, usb_y_front, z_top)))
    usb.label = usb_label

    name = f"FTDI_{usb_label}"
    model = Compound(
        children=[board, header, labels, voltage_jumper, ic, usb],
        label=name,
    )

    if export:
        STEP_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        export_step(model, str(STEP_MODELS_DIR / f"{name}.step"))

    return model


def max98357a(
    pcb_color: ColorSpec = "purple",
    header_color: ColorSpec = "yellow",
    export: bool = False,
) -> Compound:
    """Create a MAX98357A I2S 3W Class-D mono amplifier breakout module.

    Composed of a `17.7 x 18.9 x 1.6 mm` rounded-corner PCB, a 1x7 vertical
    male pin header (`LRC`, `BCLK`, `DIN`, `GAIN`, `SD`, `GND`, `Vin`),
    two corner mounting holes, two speaker output terminal holes (`-` / `+`),
    a QFN-16 MAX98357A IC, and white silkscreen labels.

    Coordinate convention:
    - Pin 1 (`LRC`) is at `(X=0, Y=0, Z=0)` with `Z=0` at the bottom of the
      header insulator (top surface of the host/carrier PCB).
    - Header pins step along `+X` by `2.54 mm`, with 5.7 mm mating posts
      extending downward (`Z < 0`) and 3.0 mm solder tails passing upward
      through the PCB (`Z = 2.5 .. 4.1 mm`).

    Args:
        pcb_color: PCB solder-mask color (default: `"purple"`).
        header_color: Pin header insulator color (default: `"yellow"`).
        export: When True, exports `./stepModels/MAX98357A.step`.

    Returns:
        A `Compound` representing the MAX98357A breakout module.
    """
    pcb_width = 17.7
    pcb_length = 18.9
    pcb_thickness = common.pcb_width_16
    corner_radius = 1.5
    edge_offset = 2.0
    pitch = common.male_pin_pitch
    ins_height = common.male_pin_insulation_height

    pin_labels = ("LRC", "BCLK", "DIN", "GAIN", "SD", "GND", "Vin")
    num_pins = len(pin_labels)

    pcb_center_x = (num_pins - 1) * pitch / 2  # 7.62 mm
    pcb_center_y = pcb_length / 2 - edge_offset  # 7.45 mm
    z_top = ins_height + pcb_thickness  # 4.1 mm

    # Through-holes relative to PCB center
    hole_dia = common.female_solder_hole_diameter
    holes: list[tuple[float, float, float]] = [
        # 1x7 pin header holes along Y = 0
        (i * pitch - pcb_center_x, 0.0 - pcb_center_y, hole_dia)
        for i in range(num_pins)
    ]
    # Two top-corner mounting holes (Ø2.5 mm)
    holes.extend(
        (side * 6.35, 14.3 - pcb_center_y, 2.5) for side in (-1, 1)
    )
    # Two speaker output terminal holes (Ø1.5 mm, 3.5 mm pitch)
    holes.extend(
        (side * 1.75, 13.5 - pcb_center_y, 1.5) for side in (-1, 1)
    )

    board = module_pcb(
        width=pcb_width,
        length=pcb_length,
        thickness=pcb_thickness,
        color=pcb_color,
        corner_radius=corner_radius,
        holes=holes,
        name="PCB",
    ).moved(Location((pcb_center_x, pcb_center_y, ins_height)))

    header = male_pin_header(
        pins=num_pins,
        rows=1,
        color=header_color,
    ).moved(Location((0.0, 0.0, ins_height), (180, 0, 0)))
    header.label = "PinHeader"

    # MAX98357A QFN-16 IC (3.0 x 3.0 x 0.75 mm)
    with BuildPart() as ic_builder, Locations((pcb_center_x, 5.5, z_top)):
        Box(3.0, 3.0, 0.75, align=(Align.CENTER, Align.CENTER, Align.MIN))
    assert ic_builder.part is not None
    ic = ic_builder.part
    ic.color = IC_BODY_COLOR
    ic.label = "MAX98357A_IC"

    # Staggered white silkscreen pin labels + module title + speaker polarity
    silk_items: list[tuple[str, str, float, float, float]] = [
        (
            f"Label_{text}",
            text,
            idx * pitch,
            1.35 if idx % 2 == 0 else -1.35,
            0.95,
        )
        for idx, text in enumerate(pin_labels)
    ]
    silk_items.extend(
        [
            ("Label_Title", "MAX98357A", pcb_center_x, 9.5, 1.5),
            ("Label_Minus", "-", pcb_center_x - 3.9, 13.5, 1.6),
            ("Label_Plus", "+", pcb_center_x + 3.9, 13.5, 1.6),
        ]
    )

    label_parts: list[Shape] = []
    for part_label, text, lx, ly, fsize in silk_items:
        with BuildPart() as text_builder:
            with BuildSketch(Plane.XY):
                Text(text, font_size=fsize, align=(Align.CENTER, Align.CENTER))
            extrude(amount=0.08)
        assert text_builder.part is not None
        part = text_builder.part.moved(Location((lx, ly, z_top)))
        part.color = SILKSCREEN_COLOR
        part.label = part_label
        label_parts.append(part)

    labels = Compound(children=label_parts, label="Labels")
    labels.color = SILKSCREEN_COLOR

    name = "MAX98357A"
    model = Compound(children=[board, header, ic, labels], label=name)

    if export:
        STEP_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        export_step(model, str(STEP_MODELS_DIR / f"{name}.step"))

    return model


def _build_smd_chip(
    center_x: float,
    center_y: float,
    z_top: float,
    length: float,
    width: float,
    height: float,
    body_color: Color,
    label: str,
    vertical: bool = False,
) -> Compound:
    """Build a 2-terminal SMD passive chip (MLCC capacitor or resistor)."""
    cap_len = min(0.45, length * 0.25)
    body_len = length - 2 * cap_len
    sx, sy = (width, body_len) if vertical else (body_len, width)
    cx, cy = (width, cap_len) if vertical else (cap_len, width)
    cap_offset = (body_len + cap_len) / 2

    with (
        BuildPart() as body_builder,
        Locations((center_x, center_y, z_top)),
    ):
        Box(sx, sy, height, align=(Align.CENTER, Align.CENTER, Align.MIN))
    assert body_builder.part is not None
    body = body_builder.part
    body.color = body_color
    body.label = f"{label}_Body"

    cap_locs = [
        (
            center_x + (0.0 if vertical else side * cap_offset),
            center_y + (side * cap_offset if vertical else 0.0),
            z_top,
        )
        for side in (-1, 1)
    ]
    with BuildPart() as caps_builder, Locations(cap_locs):
        Box(cx, cy, height + 0.04, align=(Align.CENTER, Align.CENTER, Align.MIN))
    assert caps_builder.part is not None
    caps = caps_builder.part
    caps.color = TIN_PIN_COLOR
    caps.label = f"{label}_Terminals"

    return Compound(children=[body, caps], label=label)


def _build_ams1117(center_x: float, center_y: float, z_top: float) -> Compound:
    """Build an SOT-223 AMS1117-3.3 voltage regulator (tab facing -Y)."""
    body_w = 6.5
    body_l = 3.5
    body_h = 1.6
    standoff = 0.08

    with (
        BuildPart() as body_builder,
        Locations((center_x, center_y, z_top + standoff)),
    ):
        Box(
            body_w,
            body_l,
            body_h,
            align=(Align.CENTER, Align.CENTER, Align.MIN),
        )
    assert body_builder.part is not None
    body = body_builder.part
    body.color = IC_BODY_COLOR
    body.label = "AMS1117_Body"

    # Large -Y heatsink tab + three +Y gull-wing pins
    with BuildPart() as leads_builder:
        with Locations((center_x, center_y - body_l / 2 - 0.75, z_top)):
            Box(3.0, 1.5, 0.3, align=(Align.CENTER, Align.CENTER, Align.MIN))
        for offset_x in (-2.3, 0.0, 2.3):
            with Locations(
                (center_x + offset_x, center_y + body_l / 2 + 0.7, z_top)
            ):
                Box(
                    0.7,
                    1.4,
                    0.3,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
    assert leads_builder.part is not None
    leads = leads_builder.part
    leads.color = TIN_PIN_COLOR
    leads.label = "AMS1117_Leads"

    with BuildPart() as mark_builder:
        with BuildSketch(Plane.XY):
            Text("AMS1117", font_size=1.05, align=(Align.CENTER, Align.CENTER))
        extrude(amount=0.05)
    assert mark_builder.part is not None
    marking = mark_builder.part.moved(
        Location((center_x, center_y, z_top + standoff + body_h))
    )
    marking.color = IC_MARKING_COLOR
    marking.label = "AMS1117_Marking"

    return Compound(children=[body, leads, marking], label="AMS1117")


def _build_sd_card_socket(
    x_rear: float,
    center_y: float,
    z_top: float,
) -> Compound:
    """Build a top-mounted full-size push-push SMT SD card socket.

    The rear (-X) face sits at `x_rear`, the metal shell extends along `+X`
    (`25.5 mm`), and the card insertion opening faces `+X` with a semicircular
    thumb cutout.
    """
    shell_l = 25.5
    shell_w = 26.5
    shell_h = 2.9
    wall = 0.35
    cutout_r = 8.6

    with BuildPart() as shell_builder:
        with Locations((x_rear, center_y, z_top)):
            Box(
                shell_l,
                shell_w,
                shell_h,
                align=(Align.MIN, Align.CENTER, Align.MIN),
            )
        # Front card insertion cavity opening toward +X (24.0 mm wide x 2.1 mm tall)
        with Locations((x_rear + 2.0, center_y, z_top + wall)):
            Box(
                shell_l - 1.99,
                24.0,
                2.1,
                align=(Align.MIN, Align.CENTER, Align.MIN),
                mode=Mode.SUBTRACT,
            )
        # Semicircular thumb cutout on the +X card-insertion face
        with Locations((x_rear + shell_l + 1.0, center_y, z_top - 0.01)):
            Cylinder(
                radius=cutout_r,
                height=shell_h + 0.02,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
                mode=Mode.SUBTRACT,
            )
        # Small top-cover spring/eject inspection slots
        with Locations((x_rear + 14.5, center_y + 10.6, z_top + shell_h - 0.45)):
            Box(
                4.8,
                1.6,
                0.5,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
                mode=Mode.SUBTRACT,
            )
        with Locations((x_rear + 12.0, center_y - 10.8, z_top + shell_h - 0.45)):
            Box(
                6.0,
                1.3,
                0.5,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
                mode=Mode.SUBTRACT,
            )
        # Side SMT mounting tabs flush with z_top
        for side in (-1, 1):
            y_tab = center_y + side * (shell_w / 2 + 0.55)
            for x_tab in (x_rear + 1.2, x_rear + shell_l - 2.8):
                with Locations((x_tab, y_tab, z_top)):
                    Box(
                        2.2,
                        1.4,
                        0.3,
                        align=(Align.CENTER, Align.CENTER, Align.MIN),
                    )

    assert shell_builder.part is not None
    shell = shell_builder.part
    shell.color = SHELL_COLOR
    shell.label = "SD_Shell"

    # Rear SMT signal/card-detect solder pins extending along -X from x_rear
    pin_count = 11
    pin_pitch = 2.05
    pin_y_start = center_y - (pin_count - 1) * pin_pitch / 2
    with BuildPart() as pins_builder:
        for i in range(pin_count):
            with Locations((x_rear - 1.5, pin_y_start + i * pin_pitch, z_top)):
                Box(
                    1.6,
                    0.85,
                    0.3,
                    align=(Align.MIN, Align.CENTER, Align.MIN),
                )
    assert pins_builder.part is not None
    sd_pins = pins_builder.part
    sd_pins.color = TIN_PIN_COLOR
    sd_pins.label = "SD_Contacts"

    return Compound(children=[shell, sd_pins], label="SDCardSocket")


def sd_card_reader(
    pcb_color: ColorSpec = "blue",
    header_color: ColorSpec = "black",
    export: bool = False,
) -> Compound:
    """Create a full-size SPI SD card reader breakout module.

    Composed of a `46.0 x 29.5 x 1.6 mm` blue PCB with two left-corner
    mounting holes, a top-mounted 2x8 vertical male pin header (`2.54 mm`
    pitch), white silkscreen pin and component labels (`GND`, `+3.3`, `+5`,
    `CS`, `MOSI`, `SCK`, `MISO`, `GND`), an `AMS1117-3.3` regulator, passive
    SMD capacitors (`C1`-`C4`) and pull-up resistors (`R1`-`R4`), and a
    full-size top-mounted SMT SD card socket.

    Coordinate convention:
    - Pin 1 (top-left `GND`) of the 2x8 header is at `(X=0, Y=0)`.
    - Pins step top-to-bottom along `-Y` (`Y = 0 .. -17.78 mm`) and the second
      row sits at `X = 2.54 mm`.
    - Bottom of the PCB rests on `Z=0`, top at `Z=1.6 mm`. The 2x8 header
      insulator rests on top of the PCB (`Z = 1.6 .. 4.1 mm`) with 5.7 mm
      mating posts pointing upward (`+Z`) and solder tails protruding below
      `Z=0` (`Z = -1.4 .. 1.6 mm`).

    Args:
        pcb_color: PCB solder-mask color (default: `"blue"`).
        header_color: Pin header insulator color (default: `"black"`).
        export: When True, exports `./stepModels/SD_Card_Reader.step`.

    Returns:
        A `Compound` representing the SD card reader module.
    """
    pcb_w = 46.0
    pcb_l = 29.5
    pcb_t = common.pcb_width_16
    pitch = common.male_pin_pitch
    pin_labels = ("GND", "+3.3", "+5", "CS", "MOSI", "SCK", "MISO", "GND")
    num_pins = len(pin_labels)
    rows = 2

    # Pin 1 is top-left (X=0, Y=0); pins step along -Y, rows along +X
    pcb_x_min = -2.75
    pcb_center_x = pcb_x_min + pcb_w / 2  # 20.25 mm
    pcb_center_y = -(num_pins - 1) * pitch / 2  # -8.89 mm
    pcb_y_max = pcb_center_y + pcb_l / 2  # +5.86 mm
    pcb_y_min = pcb_center_y - pcb_l / 2  # -23.64 mm
    z_top = pcb_t

    # Through-holes relative to PCB center
    hole_dia = common.female_solder_hole_diameter
    holes: list[tuple[float, float, float]] = [
        (r * pitch - pcb_center_x, -i * pitch - pcb_center_y, hole_dia)
        for r in range(rows)
        for i in range(num_pins)
    ]
    # Two left-corner mounting holes (Ø2.6 mm)
    mount_hole_dia = 2.6
    mount_x = pcb_x_min + 2.5
    holes.extend(
        [
            (mount_x - pcb_center_x, (pcb_y_max - 2.4) - pcb_center_y, mount_hole_dia),
            (mount_x - pcb_center_x, (pcb_y_min + 2.4) - pcb_center_y, mount_hole_dia),
        ]
    )

    board = module_pcb(
        width=pcb_w,
        length=pcb_l,
        thickness=pcb_t,
        color=pcb_color,
        holes=holes,
        name="PCB",
    ).moved(Location((pcb_center_x, pcb_center_y, 0.0)))

    # 2x8 vertical male header mounted on top of the PCB, rotated -90 deg around Z
    # so Pin 1 is at (0, 0), pins step along -Y, and rows sit at X = 0 and X = 2.54.
    header = male_pin_header(
        pins=num_pins,
        rows=rows,
        color=header_color,
    ).moved(Location((0.0, 0.0, z_top), (0, 0, -90)))
    header.label = "PinHeader"

    # White silkscreen pin labels to the right of the 2x8 header
    pin_label_x = pitch + common.male_pin_insulation_width / 2 + 0.55
    label_parts: list[Shape] = []
    for idx, text in enumerate(pin_labels):
        with BuildPart() as text_builder:
            with BuildSketch(Plane.XY):
                Text(text, font_size=1.25, align=(Align.MIN, Align.CENTER))
            extrude(amount=0.08)
        assert text_builder.part is not None
        part = text_builder.part.moved(
            Location((pin_label_x, -idx * pitch, z_top))
        )
        part.color = SILKSCREEN_COLOR
        part.label = f"Label_{idx + 1:02d}_{text}"
        label_parts.append(part)

    # SMD regulator, capacitors (C1-C4), and pull-up resistors (R1-R4)
    ams1117 = _build_ams1117(center_x=11.8, center_y=-2.2, z_top=z_top)
    c3 = _build_smd_chip(
        center_x=11.2,
        center_y=2.4,
        z_top=z_top,
        length=2.4,
        width=1.4,
        height=1.1,
        body_color=MLCC_BODY_COLOR,
        label="C3",
    )
    c4 = _build_smd_chip(
        center_x=16.5,
        center_y=-2.2,
        z_top=z_top,
        length=2.0,
        width=1.25,
        height=0.95,
        body_color=MLCC_BODY_COLOR,
        label="C4",
        vertical=True,
    )
    c1 = _build_smd_chip(
        center_x=11.8,
        center_y=-7.0,
        z_top=z_top,
        length=2.2,
        width=1.35,
        height=1.0,
        body_color=MLCC_BODY_COLOR,
        label="C1",
    )
    c2 = _build_smd_chip(
        center_x=11.8,
        center_y=-9.5,
        z_top=z_top,
        length=2.2,
        width=1.35,
        height=1.0,
        body_color=MLCC_BODY_COLOR,
        label="C2",
    )
    resistors = [
        _build_smd_chip(
            center_x=11.8,
            center_y=ry,
            z_top=z_top,
            length=2.0,
            width=1.25,
            height=0.55,
            body_color=RESISTOR_BODY_COLOR,
            label=rname,
        )
        for rname, ry in (
            ("R4", -12.0),
            ("R3", -14.5),
            ("R2", -17.0),
            ("R1", -19.5),
        )
    ]

    # Component designator silkscreen labels (C1-C4, R1-R4)
    designator_specs = (
        ("C3", 13.4, 2.4, Align.MIN),
        ("C4", 16.5, 0.2, Align.CENTER),
        ("C1", 13.8, -7.0, Align.MIN),
        ("C2", 13.8, -9.5, Align.MIN),
        ("R4", 13.8, -12.0, Align.MIN),
        ("R3", 13.8, -14.5, Align.MIN),
        ("R2", 13.8, -17.0, Align.MIN),
        ("R1", 13.8, -19.5, Align.MIN),
    )
    for text, lx, ly, align_x in designator_specs:
        with BuildPart() as d_builder:
            with BuildSketch(Plane.XY):
                Text(text, font_size=1.35, align=(align_x, Align.CENTER))
            extrude(amount=0.08)
        assert d_builder.part is not None
        part = d_builder.part.moved(Location((lx, ly, z_top)))
        part.color = SILKSCREEN_COLOR
        part.label = f"Label_{text}"
        label_parts.append(part)

    labels = Compound(children=label_parts, label="Silkscreen")
    labels.color = SILKSCREEN_COLOR

    # Full-size top-mounted SMT SD card socket
    sd_socket = _build_sd_card_socket(
        x_rear=19.5,
        center_y=pcb_center_y,
        z_top=z_top,
    )

    components = Compound(
        children=[ams1117, c1, c2, c3, c4, *resistors],
        label="Components",
    )

    name = "SD_Card_Reader"
    model = Compound(
        children=[board, header, labels, components, sd_socket],
        label=name,
    )

    if export:
        STEP_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        export_step(model, str(STEP_MODELS_DIR / f"{name}.step"))

    return model


def _build_lvc125a(center_x: float, center_y: float, z_top: float) -> Compound:
    """Build a TSSOP-14 74LVC125A level-shifter IC (leads on +Y and -Y)."""
    body_w = 5.0
    body_l = 4.4
    body_h = 1.05
    standoff = 0.08
    lead_pitch = 0.65
    leads_per_side = 7
    lead_w = 0.28
    lead_len = 1.0
    lead_h = 0.22

    with (
        BuildPart() as body_builder,
        Locations((center_x, center_y, z_top + standoff)),
    ):
        Box(
            body_w,
            body_l,
            body_h,
            align=(Align.CENTER, Align.CENTER, Align.MIN),
        )
    assert body_builder.part is not None
    body = body_builder.part
    body.color = IC_BODY_COLOR
    body.label = "LVC125A_Body"

    x_first = center_x - (leads_per_side - 1) * lead_pitch / 2
    lead_locations = [
        (
            x_first + i * lead_pitch,
            center_y + side * (body_l / 2 + lead_len / 2),
            z_top,
        )
        for side in (-1, 1)
        for i in range(leads_per_side)
    ]
    with BuildPart() as leads_builder, Locations(lead_locations):
        Box(
            lead_w,
            lead_len + 0.2,
            lead_h,
            align=(Align.CENTER, Align.CENTER, Align.MIN),
        )
    assert leads_builder.part is not None
    leads = leads_builder.part
    leads.color = TIN_PIN_COLOR
    leads.label = "LVC125A_Leads"

    with BuildPart() as mark_builder:
        with BuildSketch(Plane.XY):
            Text("LVC125A", font_size=0.95, align=(Align.CENTER, Align.CENTER))
        extrude(amount=0.05)
    assert mark_builder.part is not None
    marking = mark_builder.part.moved(
        Location((center_x, center_y, z_top + standoff + body_h))
    )
    marking.color = IC_MARKING_COLOR
    marking.label = "LVC125A_Marking"

    return Compound(children=[body, leads, marking], label="LVC125A")


def _build_micro_sd_socket(
    center_x: float,
    y_front: float,
    z_top: float,
) -> Compound:
    """Build a top-mounted push-push SMT Micro-SD card socket.

    The card-insertion opening sits at `y_front` facing `-Y`, with the metal
    shell extending `14.5 mm` along `+Y` and 8 rear SMT pins on the `+Y` face.
    """
    shell_w = 14.8
    shell_l = 14.5
    shell_h = 1.9
    wall = 0.3

    with BuildPart() as shell_builder:
        with Locations((center_x, y_front, z_top)):
            Box(
                shell_w,
                shell_l,
                shell_h,
                align=(Align.CENTER, Align.MIN, Align.MIN),
            )
        # Front card insertion cavity opening toward -Y (11.4 x 1.1 mm)
        with Locations((center_x, y_front - 0.01, z_top + wall)):
            Box(
                11.4,
                shell_l - 1.8,
                1.1,
                align=(Align.CENTER, Align.MIN, Align.MIN),
                mode=Mode.SUBTRACT,
            )
        # Push-push spring/latch cutout window on bottom-right of cover
        with Locations(
            (center_x + shell_w / 2 - 2.3, y_front + 3.2, z_top + shell_h - 0.4)
        ):
            Box(
                2.2,
                3.8,
                0.45,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
                mode=Mode.SUBTRACT,
            )
        # Side SMT mounting tabs flush with z_top
        for side in (-1, 1):
            x_tab = center_x + side * (shell_w / 2 + 0.45)
            with Locations((x_tab, y_front + 4.2, z_top)):
                Box(
                    1.1,
                    2.4,
                    0.28,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )

    assert shell_builder.part is not None
    shell = shell_builder.part
    shell.color = SHELL_COLOR
    shell.label = "MicroSD_Shell"

    # 8 rear SMT signal pins along the +Y edge
    pin_count = 8
    pin_pitch = 1.1
    pin_x_start = center_x - (pin_count - 1) * pin_pitch / 2 - 1.2
    with BuildPart() as pins_builder:
        for i in range(pin_count):
            with Locations((pin_x_start + i * pin_pitch, y_front + shell_l, z_top)):
                Box(
                    0.55,
                    1.1,
                    0.25,
                    align=(Align.CENTER, Align.MIN, Align.MIN),
                )
    assert pins_builder.part is not None
    sd_pins = pins_builder.part
    sd_pins.color = TIN_PIN_COLOR
    sd_pins.label = "MicroSD_Contacts"

    return Compound(children=[shell, sd_pins], label="MicroSDSocket")


def micro_sd_card_reader(
    pcb_color: ColorSpec = "blue",
    header_color: ColorSpec = "black",
    export: bool = False,
) -> Compound:
    """Create an SPI Micro-SD card reader breakout module (HW-125 / Catalex style).

    Composed of a `24.3 x 42.1 x 1.6 mm` rounded blue PCB with four `Ø2.2 mm`
    corner mounting holes, a 1x6 right-angle (angled) male pin header (`CS`,
    `SCK`, `MOSI`, `MISO`, `VCC`, `GND`), white silkscreen pin and component
    labels, a `74LVC125A` TSSOP-14 level shifter, an `AMS1117-3.3` voltage
    regulator, SMD passives (`C1`-`C4`, `R1`-`R4`), and a push-push Micro-SD
    card socket on the `-Y` edge.

    Coordinate convention:
    - Pin 1 (`CS`) solder tail enters the PCB at `(X=0, Y=0)`.
    - Pins step left-to-right along `+X` by `2.54 mm` (`CS`, `SCK`, `MOSI`,
      `MISO`, `VCC`, `GND`) with the 90-degree bent mating posts extending
      along `+Y`.
    - Bottom of the PCB rests on `Z=0`, top at `Z=1.6 mm`.

    Args:
        pcb_color: PCB solder-mask color (default: `"blue"`).
        header_color: Pin header insulator color (default: `"black"`).
        export: When True, exports `./stepModels/Micro_SD_Card_Reader.step`.

    Returns:
        A `Compound` representing the Micro-SD card reader module.
    """
    pcb_w = 24.3
    pcb_l = 42.1
    pcb_t = common.pcb_width_16
    pitch = common.male_pin_pitch
    pin_labels = ("CS", "SCK", "MOSI", "MISO", "VCC", "GND")
    num_pins = len(pin_labels)

    pcb_center_x = (num_pins - 1) * pitch / 2  # 6.35 mm
    pcb_x_min = pcb_center_x - pcb_w / 2  # -5.80 mm
    pcb_x_max = pcb_center_x + pcb_w / 2  # +18.50 mm
    # Align PCB +Y edge flush with outer face of angled header insulator
    pcb_y_max = 1.5 + common.male_pin_insulation_height  # 4.0 mm
    pcb_y_min = pcb_y_max - pcb_l  # -38.1 mm
    pcb_center_y = (pcb_y_min + pcb_y_max) / 2  # -17.05 mm
    z_top = pcb_t

    # Through-holes relative to PCB center
    hole_dia = common.female_solder_hole_diameter
    holes: list[tuple[float, float, float]] = [
        (i * pitch - pcb_center_x, 0.0 - pcb_center_y, hole_dia)
        for i in range(num_pins)
    ]
    # Four corner M2 mounting holes (Ø2.2 mm, inset 2.2 mm from edges)
    mount_inset = 2.2
    mount_dia = 2.2
    holes.extend(
        (
            sx * (pcb_w / 2 - mount_inset),
            sy * (pcb_l / 2 - mount_inset),
            mount_dia,
        )
        for sx in (-1, 1)
        for sy in (-1, 1)
    )

    board = module_pcb(
        width=pcb_w,
        length=pcb_l,
        thickness=pcb_t,
        color=pcb_color,
        corner_radius=1.0,
        holes=holes,
        name="PCB",
    ).moved(Location((pcb_center_x, pcb_center_y, 0.0)))

    header = angled_male_pin_header(
        pins=num_pins,
        rows=1,
        color=header_color,
    ).moved(Location((0.0, 0.0, z_top)))
    header.label = "PinHeader"

    # White silkscreen pin labels reading vertically (+90 deg) below the pins
    label_parts: list[Shape] = []
    for idx, text in enumerate(pin_labels):
        with BuildPart() as text_builder:
            with BuildSketch(Plane.XY):
                Text(text, font_size=1.3, align=(Align.MAX, Align.CENTER))
            extrude(amount=0.08)
        assert text_builder.part is not None
        part = text_builder.part.moved(
            Location((idx * pitch, -1.35, z_top), (0, 0, 90))
        )
        part.color = SILKSCREEN_COLOR
        part.label = f"Label_{idx + 1:02d}_{text}"
        label_parts.append(part)

    # 74LVC125A level shifter (left) and AMS1117-3.3 regulator (right, tab facing -X)
    lvc125a = _build_lvc125a(center_x=-1.5, center_y=-10.5, z_top=z_top)
    ams1117 = _build_ams1117(center_x=0.0, center_y=0.0, z_top=0.0).moved(
        Location((12.2, -9.0, z_top), (0, 0, -90))
    )

    # SMD capacitors (C1-C4) and resistors (R1-R4)
    c1 = _build_smd_chip(
        center_x=pcb_x_min + 2.0,
        center_y=-4.2,
        z_top=z_top,
        length=1.8,
        width=1.1,
        height=0.85,
        body_color=MLCC_BODY_COLOR,
        label="C1",
        vertical=True,
    )
    c2 = _build_smd_chip(
        center_x=pcb_x_max - 2.1,
        center_y=-3.2,
        z_top=z_top,
        length=1.8,
        width=1.1,
        height=0.85,
        body_color=MLCC_BODY_COLOR,
        label="C2",
        vertical=True,
    )
    c4 = _build_smd_chip(
        center_x=12.6,
        center_y=-16.5,
        z_top=z_top,
        length=1.8,
        width=1.1,
        height=0.85,
        body_color=MLCC_BODY_COLOR,
        label="C4",
        vertical=True,
    )
    c3 = _build_smd_chip(
        center_x=15.2,
        center_y=-16.5,
        z_top=z_top,
        length=2.4,
        width=1.4,
        height=1.1,
        body_color=MLCC_BODY_COLOR,
        label="C3",
        vertical=True,
    )
    resistors = [
        _build_smd_chip(
            center_x=rx,
            center_y=ry,
            z_top=z_top,
            length=1.8,
            width=1.1,
            height=0.5,
            body_color=RESISTOR_BODY_COLOR,
            label=rname,
            vertical=True,
        )
        for rname, rx, ry in (
            ("R4", -1.9, -4.0),
            ("R1", -0.2, -4.0),
            ("R2", -2.5, -16.8),
            ("R3", -0.6, -16.8),
        )
    ]

    # Component designator silkscreen labels (rotated +90 deg as in photo)
    designator_specs = (
        ("C1", pcb_x_min + 1.8, -2.1),
        ("R4", 1.1, -4.1),
        ("R1", 2.3, -4.1),
        ("C2", pcb_x_max - 3.6, -3.2),
        ("R2", -4.1, -16.8),
        ("R3", 1.0, -16.8),
        ("C4", 11.1, -16.5),
        ("C3", 16.9, -16.5),
    )
    for text, lx, ly in designator_specs:
        with BuildPart() as d_builder:
            with BuildSketch(Plane.XY):
                Text(text, font_size=1.15, align=(Align.CENTER, Align.CENTER))
            extrude(amount=0.08)
        assert d_builder.part is not None
        part = d_builder.part.moved(Location((lx, ly, z_top), (0, 0, 90)))
        part.color = SILKSCREEN_COLOR
        part.label = f"Label_{text}"
        label_parts.append(part)

    labels = Compound(children=label_parts, label="Silkscreen")
    labels.color = SILKSCREEN_COLOR

    micro_sd_socket = _build_micro_sd_socket(
        center_x=pcb_center_x,
        y_front=pcb_y_min + 2.0,
        z_top=z_top,
    )

    components = Compound(
        children=[lvc125a, ams1117, c1, c2, c3, c4, *resistors],
        label="Components",
    )

    name = "Micro_SD_Card_Reader"
    model = Compound(
        children=[board, header, labels, components, micro_sd_socket],
        label=name,
    )

    if export:
        STEP_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        export_step(model, str(STEP_MODELS_DIR / f"{name}.step"))

    return model


def _build_mini_micro_sd_socket(
    center_x: float,
    y_front: float,
    z_top: float,
) -> Compound:
    """Build a compact push-push SMT Micro-SD socket with curved front recess.

    The card-insertion opening sits at `y_front` facing `-Y`, with the metal
    shell extending `12.3 mm` along `+Y` and 8 rear SMT pins on the `+Y` face.
    """
    shell_w = 14.8
    shell_l = 12.3
    shell_h = 1.9
    wall = 0.3

    with BuildPart() as shell_builder:
        with Locations((center_x, y_front, z_top)):
            Box(
                shell_w,
                shell_l,
                shell_h,
                align=(Align.CENTER, Align.MIN, Align.MIN),
            )
        # Front card insertion cavity opening toward -Y (11.4 x 1.1 mm)
        with Locations((center_x, y_front - 0.01, z_top + wall)):
            Box(
                11.4,
                shell_l - 1.6,
                1.1,
                align=(Align.CENTER, Align.MIN, Align.MIN),
                mode=Mode.SUBTRACT,
            )
        # Curved thumb cutout on the -Y card-insertion face
        with Locations((center_x, y_front - 4.2, z_top - 0.01)):
            Cylinder(
                radius=5.5,
                height=shell_h + 0.02,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
                mode=Mode.SUBTRACT,
            )
        # Push-push spring/latch cutout window on right side of cover
        with Locations(
            (center_x + shell_w / 2 - 2.6, y_front + 5.2, z_top + shell_h - 0.4)
        ):
            Box(
                2.8,
                5.4,
                0.45,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
                mode=Mode.SUBTRACT,
            )
        # Side SMT mounting tabs flush with z_top
        for side in (-1, 1):
            x_tab = center_x + side * (shell_w / 2 + 0.55)
            with Locations((x_tab, y_front + 2.4, z_top)):
                Box(
                    1.3,
                    2.2,
                    0.28,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )

    assert shell_builder.part is not None
    shell = shell_builder.part
    shell.color = SHELL_COLOR
    shell.label = "MicroSD_Shell"

    # 8 rear SMT signal pins along the +Y edge
    pin_count = 8
    pin_pitch = 1.1
    pin_x_start = center_x - (pin_count - 1) * pin_pitch / 2 - 0.8
    with BuildPart() as pins_builder:
        for i in range(pin_count):
            with Locations(
                (pin_x_start + i * pin_pitch, y_front + shell_l, z_top)
            ):
                Box(
                    0.55,
                    0.95,
                    0.25,
                    align=(Align.CENTER, Align.MIN, Align.MIN),
                )
    assert pins_builder.part is not None
    sd_pins = pins_builder.part
    sd_pins.color = TIN_PIN_COLOR
    sd_pins.label = "MicroSD_Contacts"

    return Compound(children=[shell, sd_pins], label="MicroSDSocket")


def mini_micro_sd_card_reader(
    pcb_color: ColorSpec = "blue",
    header_color: ColorSpec = "black",
    export: bool = False,
) -> Compound:
    """Create a compact 3.3V SPI Micro-SD (TF) card reader breakout module.

    Composed of an `18.4 x 18.1 x 1.6 mm` blue PCB with two `Ø2.4 mm` side
    mounting holes, a 1x6 vertical male pin header (`GND`, `MISO`, `CLK`,
    `MOSI`, `CS`, `3V3`), white silkscreen labels, four 10 kOhm pull-up
    resistors, two decoupling capacitors (`C1`, `C2`), and a push-push SMT
    Micro-SD card socket.

    Coordinate convention (KiCad breakout module standard):
    - Pin 1 (`GND`) of the 1x6 header is at `(X=0, Y=0, Z=0)` with `Z=0` at
      the bottom of the header insulator (top of the carrier PCB).
    - Header pins step left-to-right along `+X` by `2.54 mm` (`GND`, `MISO`,
      `CLK`, `MOSI`, `CS`, `3V3`), with 5.7 mm mating posts extending downward
      (`Z < 0`) and 3.0 mm solder tails passing upward through the PCB
      (`Z = 2.5 .. 4.1 mm`).

    Args:
        pcb_color: PCB solder-mask color (default: `"blue"`).
        header_color: Pin header insulator color (default: `"black"`).
        export: When True, exports
            `./stepModels/Mini_Micro_SD_Card_Reader.step`.

    Returns:
        A `Compound` representing the compact Micro-SD card reader module.
    """
    pcb_w = 18.4
    pcb_l = 18.1
    pcb_t = common.pcb_width_16
    pitch = common.male_pin_pitch
    ins_height = common.male_pin_insulation_height
    pin_labels = ("GND", "MISO", "CLK", "MOSI", "CS", "3V3")
    num_pins = len(pin_labels)

    pcb_center_x = (num_pins - 1) * pitch / 2  # 6.35 mm
    pcb_x_min = pcb_center_x - pcb_w / 2  # -2.85 mm
    pcb_x_max = pcb_center_x + pcb_w / 2  # +15.55 mm
    pcb_y_max = 1.6
    pcb_y_min = pcb_y_max - pcb_l  # -16.5 mm
    pcb_center_y = (pcb_y_min + pcb_y_max) / 2  # -7.45 mm
    z_top = ins_height + pcb_t  # 4.1 mm

    # Through-holes relative to PCB center
    hole_dia = common.female_solder_hole_diameter
    holes: list[tuple[float, float, float]] = [
        (i * pitch - pcb_center_x, 0.0 - pcb_center_y, hole_dia)
        for i in range(num_pins)
    ]
    # Two side mounting holes (Ø2.4 mm) flanking the passives row
    mount_dia = 2.4
    mount_y = -3.2
    holes.extend(
        [
            ((pcb_x_min + 2.0) - pcb_center_x, mount_y - pcb_center_y, mount_dia),
            ((pcb_x_max - 2.0) - pcb_center_x, mount_y - pcb_center_y, mount_dia),
        ]
    )

    board = module_pcb(
        width=pcb_w,
        length=pcb_l,
        thickness=pcb_t,
        color=pcb_color,
        holes=holes,
        name="PCB",
    ).moved(Location((pcb_center_x, pcb_center_y, ins_height)))

    # 1x6 vertical male header flipped 180 deg around X so mating posts point
    # down (-Z) and 3.0 mm solder tails pass upward through the PCB.
    header = male_pin_header(
        pins=num_pins,
        rows=1,
        color=header_color,
    ).moved(Location((0.0, 0.0, ins_height), (180, 0, 0)))
    header.label = "PinHeader"

    # White silkscreen pin labels below the 1x6 header row
    label_parts: list[Shape] = []
    for idx, text in enumerate(pin_labels):
        with BuildPart() as text_builder:
            with BuildSketch(Plane.XY):
                Text(text, font_size=0.82, align=(Align.CENTER, Align.CENTER))
            extrude(amount=0.08)
        assert text_builder.part is not None
        part = text_builder.part.moved(Location((idx * pitch, -1.55, z_top)))
        part.color = SILKSCREEN_COLOR
        part.label = f"Label_{idx + 1:02d}_{text}"
        label_parts.append(part)

    # Four 10 kOhm pull-up resistors + two decoupling capacitors (C1, C2)
    passives_y = -3.3
    resistors = [
        _build_smd_chip(
            center_x=rx,
            center_y=passives_y,
            z_top=z_top,
            length=1.55,
            width=0.85,
            height=0.45,
            body_color=RESISTOR_BODY_COLOR,
            label=rname,
            vertical=True,
        )
        for rname, rx in (
            ("R1", 1.2),
            ("R2", 2.7),
            ("R3", 4.2),
            ("R4", 5.7),
        )
    ]
    c1 = _build_smd_chip(
        center_x=8.3,
        center_y=passives_y,
        z_top=z_top,
        length=1.6,
        width=0.95,
        height=0.8,
        body_color=MLCC_BODY_COLOR,
        label="C1",
        vertical=True,
    )
    c2 = _build_smd_chip(
        center_x=10.1,
        center_y=passives_y,
        z_top=z_top,
        length=1.6,
        width=0.95,
        height=0.8,
        body_color=MLCC_BODY_COLOR,
        label="C2",
        vertical=True,
    )

    # Component designator silkscreen labels
    for text, lx, ly, rot_z in (
        ("10K", -0.6, -5.2, 90),
        ("C1", 7.1, -3.3, 90),
        ("C2", 11.4, -3.3, 90),
        ("U1", 13.6, -5.6, 90),
    ):
        with BuildPart() as d_builder:
            with BuildSketch(Plane.XY):
                Text(text, font_size=0.95, align=(Align.CENTER, Align.CENTER))
            extrude(amount=0.08)
        assert d_builder.part is not None
        part = d_builder.part.moved(Location((lx, ly, z_top), (0, 0, rot_z)))
        part.color = SILKSCREEN_COLOR
        part.label = f"Label_{text}"
        label_parts.append(part)

    labels = Compound(children=label_parts, label="Silkscreen")
    labels.color = SILKSCREEN_COLOR

    micro_sd_socket = _build_mini_micro_sd_socket(
        center_x=pcb_center_x,
        y_front=pcb_y_min - 1.2,
        z_top=z_top,
    )

    components = Compound(
        children=[*resistors, c1, c2],
        label="Components",
    )

    name = "Mini_Micro_SD_Card_Reader"
    model = Compound(
        children=[board, header, labels, components, micro_sd_socket],
        label=name,
    )

    if export:
        STEP_MODELS_DIR.mkdir(parents=True, exist_ok=True)
        export_step(model, str(STEP_MODELS_DIR / f"{name}.step"))

    return model


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate 3D STEP models for IoT breakout modules."
    )
    parser.add_argument(
        "module",
        choices=(
            "bmp180",
            "ftdi",
            "max98357a",
            "sd-card-reader",
            "micro-sd-card-reader",
            "mini-micro-sd-card-reader",
        ),
        help="IoT module to generate.",
    )
    parser.add_argument(
        "--pcb-color",
        default=None,
        help=(
            "Override PCB solder-mask color (green, purple, blue, red, black, "
            "white, yellow, CSS color, or #RRGGBB)."
        ),
    )
    parser.add_argument(
        "--header-color",
        default=None,
        help="Override pin header plastic color (default depends on module).",
    )
    parser.add_argument(
        "--usb",
        choices=("mini", "micro", "usb-c"),
        default="mini",
        help="USB connector type for modules with USB (default: mini).",
    )
    parser.add_argument(
        "--export",
        action="store_true",
        help="Export the generated model to ./stepModels/.",
    )
    args = parser.parse_args()

    if args.module == "bmp180":
        bmp180(
            pcb_color=args.pcb_color if args.pcb_color is not None else "purple",
            header_color=(
                args.header_color if args.header_color is not None else "black"
            ),
            export=args.export,
        )
    elif args.module == "ftdi":
        ftdi(
            pcb_color=args.pcb_color if args.pcb_color is not None else "red",
            header_color=(
                args.header_color if args.header_color is not None else "black"
            ),
            usb_connector=args.usb,
            export=args.export,
        )
    elif args.module == "max98357a":
        max98357a(
            pcb_color=args.pcb_color if args.pcb_color is not None else "purple",
            header_color=(
                args.header_color if args.header_color is not None else "yellow"
            ),
            export=args.export,
        )
    elif args.module == "sd-card-reader":
        sd_card_reader(
            pcb_color=args.pcb_color if args.pcb_color is not None else "blue",
            header_color=(
                args.header_color if args.header_color is not None else "black"
            ),
            export=args.export,
        )
    elif args.module == "micro-sd-card-reader":
        micro_sd_card_reader(
            pcb_color=args.pcb_color if args.pcb_color is not None else "blue",
            header_color=(
                args.header_color if args.header_color is not None else "black"
            ),
            export=args.export,
        )
    elif args.module == "mini-micro-sd-card-reader":
        mini_micro_sd_card_reader(
            pcb_color=args.pcb_color if args.pcb_color is not None else "blue",
            header_color=(
                args.header_color if args.header_color is not None else "black"
            ),
            export=args.export,
        )
