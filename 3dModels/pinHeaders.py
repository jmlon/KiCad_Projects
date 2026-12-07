"""Parametric 3D models for male and female pin headers using build123d."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Literal

from build123d import (
    Align,
    Axis,
    Box,
    BuildLine,
    BuildPart,
    BuildSketch,
    Color,
    Compound,
    GridLocations,
    Location,
    Locations,
    Mode,
    Part,
    Plane,
    Polyline,
    Rectangle,
    chamfer,
    export_step,
    extrude,
    fillet,
    sweep,
)

import common

STEP_MODELS_DIR = Path(__file__).resolve().parent / "stepModels"

PLASTIC_COLOR = Color(0.12, 0.12, 0.12)
GOLD_PIN_COLOR = Color(0.85, 0.68, 0.25)
TIN_PIN_COLOR = Color(0.80, 0.80, 0.83)

HEADER_COLORS: dict[str, Color] = {
    "black": PLASTIC_COLOR,
    "white": Color(0.92, 0.92, 0.90),
    "red": Color(0.75, 0.12, 0.12),
    "blue": Color(0.12, 0.30, 0.72),
    "green": Color(0.14, 0.52, 0.22),
    "yellow": Color(0.88, 0.72, 0.10),
    "orange": Color(0.88, 0.42, 0.08),
    "gray": Color(0.45, 0.47, 0.50),
    "grey": Color(0.45, 0.47, 0.50),
}

ColorSpec = str | Color | tuple[float, float, float]


def _resolve_color(
    color: ColorSpec, default_key: str = "black"
) -> tuple[Color, str]:
    """Resolve a color specification into a `(Color, filename_suffix)` pair.

    The `default_key` (e.g. `"black"` for pin headers, `"white"` for JST PH
    connectors) returns an empty suffix so standard parts keep their canonical
    KiCad filename. Other colors return a suffix like `"_Red"` or `"_FF4400"`.
    """
    default_color = HEADER_COLORS.get(default_key, PLASTIC_COLOR)
    if isinstance(color, Color):
        if tuple(color) == tuple(default_color):
            return color, ""
        r, g, b = (round(c * 255) for c in tuple(color)[:3])
        return color, f"_{r:02X}{g:02X}{b:02X}"

    if isinstance(color, tuple):
        if len(color) != 3:
            raise ValueError(f"RGB color tuple must have 3 values, got {color}")
        resolved = Color(*color)
        r, g, b = (round(c * 255) for c in color)
        return resolved, f"_{r:02X}{g:02X}{b:02X}"

    key = color.strip().lower()
    if key in HEADER_COLORS:
        suffix = "" if key == default_key else f"_{key.capitalize()}"
        return HEADER_COLORS[key], suffix

    hex_str = key.lstrip("#")
    if len(hex_str) == 6 and all(c in "0123456789abcdef" for c in hex_str):
        rf = int(hex_str[0:2], 16) / 255.0
        gf = int(hex_str[2:4], 16) / 255.0
        bf = int(hex_str[4:6], 16) / 255.0
        return Color(rf, gf, bf), f"_{hex_str.upper()}"

    # Fall back to build123d's CSS color name support (e.g. "purple", "cyan")
    try:
        resolved = Color(key)
    except ValueError as exc:
        valid = ", ".join(k for k in HEADER_COLORS if k != "grey")
        raise ValueError(
            f"Unsupported color {color!r}. Use one of ({valid}), "
            "a CSS color name, a #RRGGBB hex string, an RGB tuple, or a Color."
        ) from exc
    return resolved, f"_{key.capitalize()}"


def _validate_counts(pins: int, rows: int) -> None:
    if pins < 1:
        raise ValueError(f"pins must be >= 1, got {pins}")
    if rows < 1:
        raise ValueError(f"rows must be >= 1, got {rows}")


def _export_model(model: Compound, filename: str) -> Path:
    STEP_MODELS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = STEP_MODELS_DIR / filename
    export_step(model, str(output_path))
    return output_path


def _build_male_pin() -> Part:
    """Build a single square male header pin centered in XY.

    Z = 0 is the bottom of the plastic insulator (PCB top surface).
    The solder tail extends below Z = 0 by `male_pin_length_over_insulator`
    (3.0 mm), and the mating post extends above the insulator by the remaining
    pin length (`male_pin_height - male_pin_insulation_height - 3.0` = 5.7 mm).
    """
    pin_size = common.male_pin_tickness
    pin_height = common.male_pin_height
    z_bottom = -common.male_pin_length_over_insulator
    tip_chamfer = min(0.15, pin_size * 0.25)

    with BuildPart() as pin_builder:
        with Locations((0, 0, z_bottom)):
            Box(
                pin_size,
                pin_size,
                pin_height,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
        top_and_bottom_edges = pin_builder.edges().filter_by_position(
            Axis.Z, z_bottom, z_bottom, inclusive=(True, True)
        ) + pin_builder.edges().filter_by_position(
            Axis.Z,
            z_bottom + pin_height,
            z_bottom + pin_height,
            inclusive=(True, True),
        )
        chamfer(top_and_bottom_edges, length=tip_chamfer)

    assert pin_builder.part is not None
    return pin_builder.part


def male_pin_header(
    pins: int,
    rows: int = 1,
    export: bool = False,
    color: ColorSpec = "black",
) -> Compound:
    """Create a vertical through-hole male pin header of `rows x pins`.

    Pin 1 is located at (X=0, Y=0) with Z=0 at the PCB top surface.
    Pins step along +X by `common.male_pin_pitch` and rows step along +Y.

    Args:
        pins: Number of pins per row.
        rows: Number of rows (default: 1).
        export: When True, exports the STEP model to `./stepModels/`.
        color: Plastic insulator color name (e.g. `"black"`, `"red"`, `"blue"`),
            `#RRGGBB` hex string, RGB float tuple, or `build123d.Color`
            (default: `"black"`).

    Returns:
        A `Compound` containing the insulator and gold-plated pins.
    """
    _validate_counts(pins, rows)
    plastic_color, color_suffix = _resolve_color(color)

    pitch = common.male_pin_pitch
    ins_height = common.male_pin_insulation_height
    ins_width = (rows - 1) * pitch + common.male_pin_insulation_width
    ins_length = pins * pitch

    center_x = (pins - 1) * pitch / 2
    center_y = (rows - 1) * pitch / 2

    # Plastic insulator with breakaway V-notches between pins
    notch_size = 0.4
    with BuildPart() as insulator_builder:
        with Locations((center_x, center_y, 0)):
            Box(
                ins_length,
                ins_width,
                ins_height,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
        if pins > 1:
            notch_locations = [
                Location(
                    ((i + 0.5) * pitch, center_y + y_sign * (ins_width / 2), 0),
                    (0, 0, 45),
                )
                for i in range(pins - 1)
                for y_sign in (-1, 1)
            ]
            with Locations(notch_locations):
                Box(
                    notch_size,
                    notch_size,
                    ins_height,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )

    assert insulator_builder.part is not None
    insulator = insulator_builder.part
    insulator.color = plastic_color
    insulator.label = "Insulator"

    # Metal pins
    single_pin = _build_male_pin()
    pin_parts = [
        single_pin.moved(Location((i * pitch, r * pitch, 0)))
        for r in range(rows)
        for i in range(pins)
    ]
    pins_compound = Compound(children=pin_parts, label="Pins")
    pins_compound.color = GOLD_PIN_COLOR

    model_name = (
        f"PinHeader_{rows}x{pins:02d}_P{pitch:.2f}mm_Vertical{color_suffix}"
    )
    model = Compound(children=[insulator, pins_compound], label=model_name)

    if export:
        _export_model(model, f"{model_name}.step")

    return model


def _build_angled_male_pin(
    y_tail: float,
    z_bend: float,
    y_tip: float,
) -> Part:
    """Build a single 90-degree bent square male header pin at `X = 0`.

    The solder tail extends vertically downward from `(0, y_tail, z_bend)` to
    `(0, y_tail, -male_pin_length_over_insulator)`, bends 90 degrees with a
    smooth radius into `+Y`, and extends horizontally to `(0, y_tip, z_bend)`.
    """
    pin_size = common.male_pin_tickness
    z_bottom = -common.male_pin_length_over_insulator
    bend_radius = 0.8
    tip_chamfer = min(0.15, pin_size * 0.25)

    with BuildPart() as pin_builder:
        with BuildLine() as path:
            wire = Polyline(
                (0, y_tail, z_bottom),
                (0, y_tail, z_bend),
                (0, y_tip, z_bend),
            )
            fillet(wire.vertices()[1], radius=bend_radius)
        with BuildSketch(Plane.XY.offset(z_bottom)), Locations((0, y_tail)):
            Rectangle(pin_size, pin_size)
        sweep(path=path.line)

        bottom_edges = pin_builder.edges().filter_by_position(
            Axis.Z, z_bottom, z_bottom, inclusive=(True, True)
        )
        front_edges = pin_builder.edges().filter_by_position(
            Axis.Y, y_tip, y_tip, inclusive=(True, True)
        )
        chamfer(bottom_edges + front_edges, length=tip_chamfer)

    assert pin_builder.part is not None
    return pin_builder.part


def angled_male_pin_header(
    pins: int,
    rows: int = 1,
    export: bool = False,
    color: ColorSpec = "black",
) -> Compound:
    """Create a right-angle (horizontal) through-hole male pin header of `rows x pins`.

    Pin 1 solder tail enters the PCB at `(X=0, Y=0, Z=0)`. Pins step along `+X`
    by `common.male_pin_pitch` and additional rows step along `+Y`. The plastic
    insulator rests on `Z=0`, solder tails extend into `Z < 0`, and the bent
    mating posts extend horizontally along `+Y`.

    Args:
        pins: Number of pins per row.
        rows: Number of rows (default: 1).
        export: When True, exports the STEP model to `./stepModels/`.
        color: Plastic insulator color name, `#RRGGBB` hex string, RGB float
            tuple, or `build123d.Color` (default: `"black"`).

    Returns:
        A `Compound` containing the insulator and gold-plated angled pins.
    """
    _validate_counts(pins, rows)
    plastic_color, color_suffix = _resolve_color(color)

    pitch = common.male_pin_pitch
    ins_depth = common.male_pin_insulation_height  # 2.5 mm along +Y
    ins_height = (rows - 1) * pitch + common.male_pin_insulation_width  # Z
    ins_length = pins * pitch  # X

    bend_clearance = 1.5
    ins_y_start = (rows - 1) * pitch + bend_clearance
    mating_length = (
        common.male_pin_height
        - common.male_pin_insulation_height
        - common.male_pin_length_over_insulator
    )
    y_tip = ins_y_start + ins_depth + mating_length

    center_x = (pins - 1) * pitch / 2
    center_y = ins_y_start + ins_depth / 2

    # Plastic insulator resting on Z=0 with breakaway V-notches between pins
    notch_size = 0.4
    with BuildPart() as insulator_builder:
        with Locations((center_x, center_y, 0)):
            Box(
                ins_length,
                ins_depth,
                ins_height,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
        if pins > 1:
            notch_locations = [
                Location(
                    ((i + 0.5) * pitch, center_y, z_face),
                    (0, 45, 0),
                )
                for i in range(pins - 1)
                for z_face in (0.0, ins_height)
            ]
            with Locations(notch_locations):
                Box(
                    notch_size,
                    ins_depth,
                    notch_size,
                    align=(Align.CENTER, Align.CENTER, Align.CENTER),
                    mode=Mode.SUBTRACT,
                )

    assert insulator_builder.part is not None
    insulator = insulator_builder.part
    insulator.color = plastic_color
    insulator.label = "Insulator"

    # Metal 90-degree bent pins: inner row (closest to insulator) bends lowest
    pin_parts: list[Part] = []
    for r in range(rows):
        y_tail = r * pitch
        z_bend = common.male_pin_insulation_width / 2 + (rows - 1 - r) * pitch
        row_pin = _build_angled_male_pin(
            y_tail=y_tail, z_bend=z_bend, y_tip=y_tip
        )
        for i in range(pins):
            pin_parts.append(row_pin.moved(Location((i * pitch, 0, 0))))

    pins_compound = Compound(children=pin_parts, label="Pins")
    pins_compound.color = GOLD_PIN_COLOR

    model_name = (
        f"PinHeader_{rows}x{pins:02d}_P{pitch:.2f}mm_Horizontal{color_suffix}"
    )
    model = Compound(children=[insulator, pins_compound], label=model_name)

    if export:
        _export_model(model, f"{model_name}.step")

    return model


def _build_female_solder_tail() -> Part:
    """Build a single female header solder tail centered in XY."""
    tail_width = common.male_pin_tickness
    tail_thickness = 0.4
    tail_length = common.female_solder_tail_length
    embed_depth = 0.5
    z_bottom = -tail_length
    tip_chamfer = 0.12

    with BuildPart() as tail_builder:
        with Locations((0, 0, z_bottom)):
            Box(
                tail_width,
                tail_thickness,
                tail_length + embed_depth,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
        bottom_edges = tail_builder.edges().filter_by_position(
            Axis.Z, z_bottom, z_bottom, inclusive=(True, True)
        )
        chamfer(bottom_edges, length=tip_chamfer)

    assert tail_builder.part is not None
    return tail_builder.part


def female_pin_header(
    pins: int,
    rows: int = 1,
    export: bool = False,
    color: ColorSpec = "black",
) -> Compound:
    """Create a vertical through-hole female pin header (socket) of `rows x pins`.

    Pin 1 is located at (X=0, Y=0) with Z=0 at the PCB top surface.
    Pins step along +X by `common.female_pin_pitch` and rows step along +Y.

    Args:
        pins: Number of pins per row.
        rows: Number of rows (default: 1).
        export: When True, exports the STEP model to `./stepModels/`.
        color: Plastic housing color name (e.g. `"black"`, `"red"`, `"blue"`),
            `#RRGGBB` hex string, RGB float tuple, or `build123d.Color`
            (default: `"black"`).

    Returns:
        A `Compound` containing the housing and solder tails.
    """
    _validate_counts(pins, rows)
    plastic_color, color_suffix = _resolve_color(color)

    pitch = common.female_pin_pitch
    housing_height = common.female_housing_height
    housing_width = (rows - 1) * pitch + common.female_housing_width
    housing_length = pins * pitch

    center_x = (pins - 1) * pitch / 2
    center_y = (rows - 1) * pitch / 2

    socket_opening = common.female_solder_hole_diameter
    socket_depth = min(6.0, housing_height - 1.5)
    lead_in_depth = 0.3
    lead_in_size = socket_opening + 2 * lead_in_depth

    with BuildPart() as housing_builder:
        with Locations((center_x, center_y, 0)):
            Box(
                housing_length,
                housing_width,
                housing_height,
                align=(Align.CENTER, Align.CENTER, Align.MIN),
            )
        # Socket pockets
        with (
            BuildSketch(Plane.XY.offset(housing_height)),
            Locations((center_x, center_y)),
            GridLocations(pitch, pitch, pins, rows),
        ):
            Rectangle(socket_opening, socket_opening)
        extrude(amount=-socket_depth, mode=Mode.SUBTRACT)

        # Chamfered lead-in funnel at the top of each socket
        with (
            BuildSketch(Plane.XY.offset(housing_height)),
            Locations((center_x, center_y)),
            GridLocations(pitch, pitch, pins, rows),
        ):
            Rectangle(lead_in_size, lead_in_size)
        extrude(amount=-lead_in_depth, taper=45, mode=Mode.SUBTRACT)

    assert housing_builder.part is not None
    housing = housing_builder.part
    housing.color = plastic_color
    housing.label = "Housing"

    # Solder tails
    single_tail = _build_female_solder_tail()
    tail_parts = [
        single_tail.moved(Location((i * pitch, r * pitch, 0)))
        for r in range(rows)
        for i in range(pins)
    ]
    tails_compound = Compound(children=tail_parts, label="SolderTails")
    tails_compound.color = TIN_PIN_COLOR

    model_name = (
        f"PinSocket_{rows}x{pins:02d}_P{pitch:.2f}mm_Vertical{color_suffix}"
    )
    model = Compound(children=[housing, tails_compound], label=model_name)

    if export:
        _export_model(model, f"{model_name}.step")

    return model


def jst_ph_connector(
    pins: int,
    orientation: Literal["vertical", "horizontal", "angled"] = "horizontal",
    mount: Literal["smt", "tht"] | None = None,
    export: bool = False,
    color: ColorSpec = "white",
) -> Compound:
    """Create a JST PH 2.0 mm shrouded PCB header connector.

    Dimensions follow the JST PH 2.0 mm series (`A = (pins - 1) * 2.0 mm`,
    housing width `B = A + 4.0 mm`):
    - **Horizontal / angled** (`S*B-PH-SM4-TB` / `S*B-PH-K-S`): `B x 7.6 x 4.8 mm`
      shrouded housing resting on `Z=0` with the mating opening at `Y=0` facing
      `-Y` and the body extending along `+Y`. Pin 1 is at `X=0` and pins step
      along `+X` at 2.0 mm pitch. Defaults to `mount="smt"` (rear gull-wing
      solder leads and side mounting tabs flush with `Z=0`); `mount="tht"`
      replaces them with 3.4 mm through-hole solder tails extending into `Z < 0`.
    - **Vertical** (`B*B-PH-K-S`): `B x 4.5 x 6.0 mm` shrouded housing centered
      at `Y=0`, resting on `Z=0` with the mating opening facing `+Z`. Defaults
      to `mount="tht"` (3.4 mm through-hole solder tails extending into `Z < 0`).

    Args:
        pins: Number of poles/pins (typically 2 to 16).
        orientation: `"horizontal"` / `"angled"` (side-entry, default) or
            `"vertical"` (top-entry).
        mount: `"smt"` or `"tht"` (default: `"smt"` for horizontal, `"tht"`
            for vertical).
        export: When True, exports the STEP model to `./stepModels/`.
        color: Plastic housing color (default: `"white"`).

    Returns:
        A `Compound` containing the shrouded housing and tin-plated contacts.
    """
    if pins < 2:
        raise ValueError(f"JST PH connector requires pins >= 2, got {pins}")
    if orientation not in ("vertical", "horizontal", "angled"):
        raise ValueError(
            "orientation must be 'vertical', 'horizontal', or 'angled', "
            f"got {orientation!r}"
        )

    is_vertical = orientation == "vertical"
    resolved_mount = (
        mount if mount is not None else ("tht" if is_vertical else "smt")
    )
    if resolved_mount not in ("smt", "tht"):
        raise ValueError(
            f"mount must be 'smt' or 'tht', got {resolved_mount!r}"
        )
    if is_vertical and resolved_mount == "smt":
        raise ValueError("Vertical JST PH connector only supports mount='tht'.")

    plastic_color, color_suffix = _resolve_color(color, default_key="white")
    pitch = common.jst_ph_pitch
    pin_size = common.jst_ph_pin_size
    tail_len = common.jst_ph_solder_tail_length

    span_a = (pins - 1) * pitch
    width_b = span_a + 4.0
    center_x = span_a / 2
    wall = 0.8
    back_wall = 1.2

    if is_vertical:
        depth = common.jst_ph_vertical_depth  # 4.5 mm
        height = common.jst_ph_vertical_height  # 6.0 mm
        cavity_w = width_b - 2 * wall
        cavity_d = depth - 2 * wall
        cavity_h = height - back_wall

        with BuildPart() as housing_builder:
            with Locations((center_x, 0.0, 0.0)):
                Box(
                    width_b,
                    depth,
                    height,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
            # Top mating cavity
            with Locations((center_x, 0.0, back_wall)):
                Box(
                    cavity_w,
                    cavity_d,
                    cavity_h + 0.01,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                    mode=Mode.SUBTRACT,
                )
            # Polarization keying slots on the -Y front wall
            slot_w = 1.1
            slot_h = 2.6
            slot_offsets = (
                (-cavity_w / 2 + 1.0, cavity_w / 2 - 1.0)
                if pins >= 3
                else (0.0,)
            )
            for sx in slot_offsets:
                with Locations((center_x + sx, -depth / 2, height - slot_h)):
                    Box(
                        slot_w,
                        wall + 0.2,
                        slot_h + 0.01,
                        align=(Align.CENTER, Align.MIN, Align.MIN),
                        mode=Mode.SUBTRACT,
                    )

        assert housing_builder.part is not None
        housing = housing_builder.part
        housing.color = plastic_color
        housing.label = "Housing"

        # Vertical square pins extending from -tail_len up into the cavity
        pin_top_z = height - 1.2
        with BuildPart() as single_pin_builder:
            with Locations((0.0, 0.0, -tail_len)):
                Box(
                    pin_size,
                    pin_size,
                    tail_len + pin_top_z,
                    align=(Align.CENTER, Align.CENTER, Align.MIN),
                )
            tip_edges = single_pin_builder.edges().filter_by_position(
                Axis.Z, -tail_len, -tail_len, inclusive=(True, True)
            ) + single_pin_builder.edges().filter_by_position(
                Axis.Z, pin_top_z, pin_top_z, inclusive=(True, True)
            )
            chamfer(tip_edges, length=0.1)

        assert single_pin_builder.part is not None
        pin_parts = [
            single_pin_builder.part.moved(Location((i * pitch, 0.0, 0.0)))
            for i in range(pins)
        ]
        pins_compound = Compound(children=pin_parts, label="Pins")
        pins_compound.color = TIN_PIN_COLOR

        model_name = f"JST_PH_1x{pins:02d}_P{pitch:.2f}mm_Vertical{color_suffix}"
        model = Compound(children=[housing, pins_compound], label=model_name)
    else:
        depth = common.jst_ph_horizontal_depth  # 7.6 mm along +Y
        height = common.jst_ph_horizontal_height  # 4.8 mm along +Z
        cavity_w = width_b - 2 * wall
        cavity_d = depth - back_wall
        cavity_h = height - 2 * wall
        pin_z = height / 2 - 0.15

        with BuildPart() as housing_builder:
            with Locations((center_x, 0.0, 0.0)):
                Box(
                    width_b,
                    depth,
                    height,
                    align=(Align.CENTER, Align.MIN, Align.MIN),
                )
            # Front mating cavity open at Y = 0 facing -Y
            with Locations((center_x, -0.01, wall)):
                Box(
                    cavity_w,
                    cavity_d + 0.01,
                    cavity_h,
                    align=(Align.CENTER, Align.MIN, Align.MIN),
                    mode=Mode.SUBTRACT,
                )
            # Top polarization / locking notches near the front opening
            notch_w = 1.2
            notch_d = 3.0
            notch_offsets = (
                (-cavity_w / 2 + 1.0, cavity_w / 2 - 1.0)
                if pins >= 3
                else (0.0,)
            )
            for nx in notch_offsets:
                with Locations((center_x + nx, -0.01, height - wall - 0.01)):
                    Box(
                        notch_w,
                        notch_d,
                        wall + 0.02,
                        align=(Align.CENTER, Align.MIN, Align.MIN),
                        mode=Mode.SUBTRACT,
                    )

        assert housing_builder.part is not None
        housing = housing_builder.part
        housing.color = plastic_color
        housing.label = "Housing"

        # Mating pins inside shroud + rear SMT gull-wing leads or THT tails
        pin_front_y = 1.2
        pin_parts = []
        if resolved_mount == "smt":
            lead_len = 1.6
            lead_t = 0.25
            with BuildPart() as single_pin_builder:
                # Horizontal mating post inside shroud
                with Locations((0.0, pin_front_y, pin_z)):
                    Box(
                        pin_size,
                        depth - pin_front_y + 0.4,
                        pin_size,
                        align=(Align.CENTER, Align.MIN, Align.CENTER),
                    )
                # Vertical drop at rear face down to Z = 0
                with Locations((0.0, depth + 0.15, 0.0)):
                    Box(
                        pin_size,
                        lead_t,
                        pin_z + pin_size / 2,
                        align=(Align.CENTER, Align.MIN, Align.MIN),
                    )
                # Horizontal SMT solder foot flush with Z = 0
                with Locations((0.0, depth + 0.15, 0.0)):
                    Box(
                        pin_size,
                        lead_len,
                        lead_t,
                        align=(Align.CENTER, Align.MIN, Align.MIN),
                    )
            assert single_pin_builder.part is not None
            for i in range(pins):
                pin_parts.append(
                    single_pin_builder.part.moved(
                        Location((i * pitch, 0.0, 0.0))
                    )
                )

            # Two side SMT reinforcement mounting tabs flush with Z = 0
            tab_w = 1.2
            tab_d = 3.2
            tab_t = 0.3
            for side in (-1, 1):
                tab_x = center_x + side * (width_b / 2 + tab_w / 2 - 0.2)
                with (
                    BuildPart() as tab_builder,
                    Locations((tab_x, 1.4, 0.0)),
                ):
                    Box(
                        tab_w,
                        tab_d,
                        tab_t,
                        align=(Align.CENTER, Align.MIN, Align.MIN),
                    )
                assert tab_builder.part is not None
                pin_parts.append(tab_builder.part)
            mount_suffix = "_SMT"
        else:
            tail_y = depth - 0.6
            with BuildPart() as single_pin_builder:
                with Locations((0.0, pin_front_y, pin_z)):
                    Box(
                        pin_size,
                        tail_y - pin_front_y + pin_size / 2,
                        pin_size,
                        align=(Align.CENTER, Align.MIN, Align.CENTER),
                    )
                with Locations((0.0, tail_y, -tail_len)):
                    Box(
                        pin_size,
                        pin_size,
                        tail_len + pin_z + pin_size / 2,
                        align=(Align.CENTER, Align.CENTER, Align.MIN),
                    )
            assert single_pin_builder.part is not None
            for i in range(pins):
                pin_parts.append(
                    single_pin_builder.part.moved(
                        Location((i * pitch, 0.0, 0.0))
                    )
                )
            mount_suffix = ""

        pins_compound = Compound(children=pin_parts, label="Pins")
        pins_compound.color = TIN_PIN_COLOR

        model_name = (
            f"JST_PH_1x{pins:02d}_P{pitch:.2f}mm_Horizontal"
            f"{mount_suffix}{color_suffix}"
        )
        model = Compound(children=[housing, pins_compound], label=model_name)

    if export:
        _export_model(model, f"{model_name}.step")

    return model


def jst_ph_plug(
    pins: int,
    export: bool = False,
    color: ColorSpec = "white",
) -> Compound:
    """Create a JST PH 2.0 mm wire-side mating plug housing (`PHR-*` / `A2001-*Y`).

    Dimensions follow the JST PH 2.0 mm crimp housing specification:
    - Pin span `A = (pins - 1) * 2.0 mm`, overall flange width
      `B = A + 3.8 mm`, mating nose width `A + 2.2 mm`.
    - Total length `7.0 mm` along `+Y` (front mating face at `Y = 0` facing
      `-Y`, wire-entry face at `Y = 7.0`).
    - Resting on `Z = 0` with `3.4 mm` mating nose height stepping up to
      `4.2 mm` at the rear grip flange, top polarization ribs, front pin
      cavities, rear wire-entry pockets, and contact-lance windows.

    Args:
        pins: Number of poles/pins (typically 2 to 16).
        export: When True, exports the STEP model to `./stepModels/`.
        color: Plastic housing color (default: `"white"`).

    Returns:
        A `Compound` containing the plug housing.
    """
    if pins < 2:
        raise ValueError(f"JST PH plug requires pins >= 2, got {pins}")

    plastic_color, color_suffix = _resolve_color(color, default_key="white")
    pitch = common.jst_ph_pitch
    length = common.jst_ph_plug_length  # 7.0 mm along +Y
    full_h = common.jst_ph_plug_height  # 4.2 mm
    nose_h = common.jst_ph_plug_nose_height  # 3.4 mm

    span_a = (pins - 1) * pitch
    width_b = span_a + 3.8  # outer rear grip flange width
    nose_w = span_a + 2.2  # mating section width that fits inside PCB shroud
    center_x = span_a / 2
    flange_d = 1.6  # rear grip flange depth along Y
    nose_d = length - flange_d  # 5.4 mm

    with BuildPart() as plug_builder:
        # Main mating body (Y = 0 .. nose_d, Z = 0 .. nose_h)
        with Locations((center_x, 0.0, 0.0)):
            Box(
                nose_w,
                nose_d,
                nose_h,
                align=(Align.CENTER, Align.MIN, Align.MIN),
            )
        # Rear stepped grip flange (Y = nose_d .. length, Z = 0 .. full_h)
        with Locations((center_x, nose_d, 0.0)):
            Box(
                width_b,
                flange_d,
                full_h,
                align=(Align.CENTER, Align.MIN, Align.MIN),
            )
        # Top polarization guide ribs along the mating section
        rib_w = 0.9
        rib_d = 3.2
        rib_h = full_h - nose_h  # 0.8 mm flush with rear flange top
        rib_offsets = (
            (-nose_w / 2 + 0.9, nose_w / 2 - 0.9) if pins >= 3 else (0.0,)
        )
        for rx in rib_offsets:
            with Locations((center_x + rx, 0.4, nose_h)):
                Box(
                    rib_w,
                    rib_d,
                    rib_h,
                    align=(Align.CENTER, Align.MIN, Align.MIN),
                )
        # Front pin-entry cavities (Y = 0 .. 5.2)
        pin_cav = 0.9
        for i in range(pins):
            with Locations((i * pitch, -0.01, nose_h / 2)):
                Box(
                    pin_cav,
                    5.2,
                    pin_cav,
                    align=(Align.CENTER, Align.MIN, Align.CENTER),
                    mode=Mode.SUBTRACT,
                )
        # Rear wire-entry pockets (Y = 4.2 .. length)
        for i in range(pins):
            with Locations((i * pitch, length - 2.8, nose_h / 2)):
                Box(
                    1.3,
                    2.85,
                    1.8,
                    align=(Align.CENTER, Align.MIN, Align.CENTER),
                    mode=Mode.SUBTRACT,
                )
        # Top contact-lance locking windows
        for i in range(pins):
            with Locations((i * pitch, 2.2, nose_h - 0.6)):
                Box(
                    1.0,
                    1.8,
                    0.7,
                    align=(Align.CENTER, Align.MIN, Align.MIN),
                    mode=Mode.SUBTRACT,
                )

    assert plug_builder.part is not None
    housing = plug_builder.part
    housing.color = plastic_color
    housing.label = "Housing"

    model_name = f"JST_PH_Plug_1x{pins:02d}_P{pitch:.2f}mm{color_suffix}"
    model = Compound(children=[housing], label=model_name)

    if export:
        _export_model(model, f"{model_name}.step")

    return model


def pin_header(
    pins: int,
    header_type: Literal["male", "female"] = "male",
    rows: int = 1,
    export: bool = False,
    color: ColorSpec = "black",
    orientation: Literal["vertical", "horizontal", "angled"] = "vertical",
) -> Compound:
    """Create a male or female pin header of `rows x pins`.

    Args:
        pins: Number of pins per row.
        header_type: `"male"` or `"female"` (default: `"male"`).
        rows: Number of rows (default: 1).
        export: When True, exports the STEP model to `./stepModels/`.
        color: Plastic housing/insulator color (default: `"black"`).
        orientation: `"vertical"` (default), `"horizontal"`, or `"angled"`
            (right-angle; supported for male headers).

    Returns:
        A `Compound` representing the requested pin header.
    """
    if orientation not in ("vertical", "horizontal", "angled"):
        raise ValueError(
            "orientation must be 'vertical', 'horizontal', or 'angled', "
            f"got {orientation!r}"
        )

    if header_type == "male":
        if orientation == "vertical":
            return male_pin_header(
                pins=pins, rows=rows, export=export, color=color
            )
        return angled_male_pin_header(
            pins=pins, rows=rows, export=export, color=color
        )
    if header_type == "female":
        if orientation != "vertical":
            raise ValueError(
                "Angled/horizontal orientation is only supported for male "
                "pin headers."
            )
        return female_pin_header(
            pins=pins, rows=rows, export=export, color=color
        )
    raise ValueError(
        f"header_type must be 'male' or 'female', got {header_type!r}"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=(
            "Generate 3D STEP models for male/female pin headers and "
            "JST PH 2.0 mm connectors."
        )
    )
    parser.add_argument("pins", type=int, help="Number of pins per row.")
    parser.add_argument(
        "--type",
        dest="header_type",
        choices=("male", "female", "jst-ph", "jst-ph-plug"),
        default="male",
        help="Connector type (default: male).",
    )
    parser.add_argument(
        "--rows",
        type=int,
        default=1,
        help="Number of rows (default: 1; ignored for jst-ph).",
    )
    parser.add_argument(
        "--orientation",
        choices=("vertical", "horizontal", "angled"),
        default=None,
        help=(
            "Connector orientation: vertical or horizontal/angled "
            "(default: vertical for pin headers, horizontal for jst-ph)."
        ),
    )
    parser.add_argument(
        "--mount",
        choices=("smt", "tht"),
        default=None,
        help=(
            "Mounting style for jst-ph: smt (default for horizontal) or "
            "tht (default for vertical)."
        ),
    )
    parser.add_argument(
        "--color",
        default=None,
        help=(
            "Plastic housing color name (black, white, red, blue, green, "
            "yellow, orange, gray, or CSS color) or #RRGGBB hex "
            "(default: black for pin headers, white for jst-ph)."
        ),
    )
    parser.add_argument(
        "--export",
        action="store_true",
        help="Export the generated model to ./stepModels/.",
    )
    args = parser.parse_args()
    if args.header_type == "jst-ph":
        jst_ph_connector(
            pins=args.pins,
            orientation=(
                args.orientation
                if args.orientation is not None
                else "horizontal"
            ),
            mount=args.mount,
            export=args.export,
            color=args.color if args.color is not None else "white",
        )
    elif args.header_type == "jst-ph-plug":
        jst_ph_plug(
            pins=args.pins,
            export=args.export,
            color=args.color if args.color is not None else "white",
        )
    else:
        pin_header(
            pins=args.pins,
            header_type=args.header_type,
            rows=args.rows,
            export=args.export,
            color=args.color if args.color is not None else "black",
            orientation=(
                args.orientation
                if args.orientation is not None
                else "vertical"
            ),
        )
