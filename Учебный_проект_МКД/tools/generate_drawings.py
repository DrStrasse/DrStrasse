#!/usr/bin/env python3
"""Build schematic 2D DXF study drawings. Units are mm; geometry is 1:1 in modelspace."""
from pathlib import Path
import ezdxf
from ezdxf.enums import TextEntityAlignment

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Чертежи"
LAYER_DATA = {
    "A-WALL": (7, 50, "CONTINUOUS"), "A-PARTITION": (7, 25, "CONTINUOUS"),
    "A-CORE": (1, 50, "CONTINUOUS"), "A-WINDOW": (4, 25, "CONTINUOUS"),
    "A-DOOR": (2, 18, "CONTINUOUS"), "A-STAIR": (8, 18, "CONTINUOUS"),
    "A-AXIS": (8, 13, "CENTER"), "A-DIM": (7, 13, "CONTINUOUS"),
    "A-ANNO": (7, 18, "CONTINUOUS"), "A-FACADE": (30, 13, "CONTINUOUS"),
    "A-FACADE-DARK": (8, 13, "CONTINUOUS"), "A-FLOOR": (8, 18, "CONTINUOUS"),
    "K-COLUMN": (5, 35, "CONTINUOUS"), "K-CORE": (1, 50, "CONTINUOUS"),
    "K-SLAB": (8, 18, "CONTINUOUS"),
}


def document():
    doc = ezdxf.new("R2013")
    doc.linetypes.new("CENTER", dxfattribs={
        "description": "Center line: dash, gap, dot, gap",
        "pattern": [3.175, -0.635, 0.635, -0.635],
    })
    doc.units = ezdxf.units.MM
    doc.header["$INSUNITS"] = 4
    doc.header["$MEASUREMENT"] = 1
    doc.header["$LUNITS"] = 2
    doc.header["$LUPREC"] = 0
    doc.header["$LTSCALE"] = 1
    for name, (color, weight, ltype) in LAYER_DATA.items():
        if name not in doc.layers:
            doc.layers.new(name, dxfattribs={"color": color, "lineweight": weight, "linetype": ltype})
    return doc, doc.modelspace()


def line(msp, p1, p2, layer):
    return msp.add_line(p1, p2, dxfattribs={"layer": layer})


def rect(msp, x1, y1, x2, y2, layer, close=True):
    return msp.add_lwpolyline([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], close=close,
                              dxfattribs={"layer": layer})


def solid_rect(msp, x1, y1, x2, y2, layer):
    # SOLID vertex order in DXF uses the third and fourth corners in reversed order.
    return msp.add_solid([(x1, y1), (x2, y1), (x1, y2), (x2, y2)], dxfattribs={"layer": layer})


def text(msp, value, x, y, height=220, layer="A-ANNO", align=TextEntityAlignment.MIDDLE_CENTER, rotation=0):
    entity = msp.add_text(value, dxfattribs={"height": height, "layer": layer, "rotation": rotation,
                                            "style": "Standard"})
    entity.set_placement((x, y), align=align)
    return entity


def note_block(msp, lines, x=0, y=-3000, height=230, step=360):
    for i, value in enumerate(lines):
        text(msp, value, x, y - step * i, height, "A-ANNO", TextEntityAlignment.LEFT)


def h_segments(msp, y, x1, x2, openings, layer):
    cursor = x1
    for a, b in sorted(openings):
        a, b = max(x1, a), min(x2, b)
        if a > cursor:
            line(msp, (cursor, y), (a, y), layer)
        cursor = max(cursor, b)
    if cursor < x2:
        line(msp, (cursor, y), (x2, y), layer)


def v_segments(msp, x, y1, y2, openings, layer):
    cursor = y1
    for a, b in sorted(openings):
        a, b = max(y1, a), min(y2, b)
        if a > cursor:
            line(msp, (x, cursor), (x, a), layer)
        cursor = max(cursor, b)
    if cursor < y2:
        line(msp, (x, cursor), (x, y2), layer)


def dim_h(msp, x1, x2, y_obj, y_dim, label):
    tick = 110
    line(msp, (x1, y_obj), (x1, y_dim - 100), "A-DIM")
    line(msp, (x2, y_obj), (x2, y_dim - 100), "A-DIM")
    line(msp, (x1, y_dim), (x2, y_dim), "A-DIM")
    for x in (x1, x2):
        line(msp, (x - tick, y_dim - tick), (x + tick, y_dim + tick), "A-DIM")
    text(msp, label, (x1 + x2) / 2, y_dim + 180, 220, "A-DIM")


def dim_v(msp, y1, y2, x_obj, x_dim, label):
    tick = 110
    line(msp, (x_obj, y1), (x_dim + 100, y1), "A-DIM")
    line(msp, (x_obj, y2), (x_dim + 100, y2), "A-DIM")
    line(msp, (x_dim, y1), (x_dim, y2), "A-DIM")
    for y in (y1, y2):
        line(msp, (x_dim - tick, y - tick), (x_dim + tick, y + tick), "A-DIM")
    text(msp, label, x_dim - 180, (y1 + y2) / 2, 220, "A-DIM", rotation=90)


def axis_grid(msp, xs, ys, x_min, x_max, y_min, y_max):
    letters = "АБВГДЕЖЗ"
    for i, x in enumerate(xs, 1):
        line(msp, (x, y_min - 600), (x, y_max + 600), "A-AXIS")
        for y in (y_min - 950, y_max + 950):
            msp.add_circle((x, y), 330, dxfattribs={"layer": "A-AXIS"})
            text(msp, str(i), x, y, 220, "A-AXIS")
    for i, y in enumerate(ys):
        line(msp, (x_min - 600, y), (x_max + 600, y), "A-AXIS")
        for x in (x_min - 950, x_max + 950):
            msp.add_circle((x, y), 330, dxfattribs={"layer": "A-AXIS"})
            text(msp, letters[i], x, y, 220, "A-AXIS")


def window_h(msp, x1, x2, y1, y2):
    line(msp, (x1, y1), (x1, y2), "A-WINDOW")
    line(msp, (x2, y1), (x2, y2), "A-WINDOW")
    line(msp, (x1, (y1 + y2) / 2), (x2, (y1 + y2) / 2), "A-WINDOW")


def window_v(msp, x1, x2, y1, y2):
    line(msp, (x1, y1), (x2, y1), "A-WINDOW")
    line(msp, (x1, y2), (x2, y2), "A-WINDOW")
    line(msp, ((x1 + x2) / 2, y1), ((x1 + x2) / 2, y2), "A-WINDOW")


def make_plan():
    doc, msp = document()
    axis_grid(msp, [0, 6000, 12000, 18000], [0, 5000, 10000, 15000], 0, 18000, 0, 15000)
    windows = [(1000, 2600), (4100, 5700), (12300, 13900), (15400, 17000)]
    side_windows = [(1000, 2400), (3900, 5300), (9700, 11100), (12700, 14100)]
    # External wall lines; nominal thickness shown only schematically.
    for y in (0, 250):
        h_segments(msp, y, 0, 18000, windows, "A-WALL")
    for y in (14750, 15000):
        h_segments(msp, y, 0, 18000, windows, "A-WALL")
    for x in (0, 250):
        v_segments(msp, x, 0, 15000, side_windows, "A-WALL")
    for x in (17750, 18000):
        v_segments(msp, x, 0, 15000, side_windows, "A-WALL")
    for a, b in windows:
        window_h(msp, a, b, 0, 250)
        window_h(msp, a, b, 14750, 15000)
    for a, b in side_windows:
        window_v(msp, 0, 250, a, b)
        window_v(msp, 17750, 18000, a, b)

    # Four schematic apartment zones and a central common core.
    for y in (7400, 7600):
        h_segments(msp, y, 250, 6000, [], "A-PARTITION")
        h_segments(msp, y, 12000, 17750, [], "A-PARTITION")
    cx1, cx2, cy1, cy2 = 6000, 12000, 4000, 11000
    for y in (cy1, cy1 + 200, cy2 - 200, cy2):
        h_segments(msp, y, cx1, cx2, [], "A-CORE")
    door_gaps = [(6100, 7000), (8000, 8900)]
    for x in (cx1, cx1 + 200):
        v_segments(msp, x, cy1, cy2, door_gaps, "A-CORE")
    for x in (cx2 - 200, cx2):
        v_segments(msp, x, cy1, cy2, door_gaps, "A-CORE")
    for y in (6550, 8450):
        line(msp, (6200, y), (5300, y), "A-DOOR")
        msp.add_arc((6200, y), 900, 90, 180, dxfattribs={"layer": "A-DOOR"})
        line(msp, (11800, y), (12700, y), "A-DOOR")
        msp.add_arc((11800, y), 900, 0, 90, dxfattribs={"layer": "A-DOOR"})

    # Two lift shafts and a diagrammatic stair inside the core.
    rect(msp, 6400, 9000, 8000, 10600, "A-WINDOW")
    rect(msp, 8100, 9000, 9700, 10600, "A-WINDOW")
    text(msp, "ЛИФТ", 7200, 9800, 190)
    text(msp, "ЛИФТ", 8900, 9800, 190)
    rect(msp, 8200, 4500, 11400, 8400, "A-STAIR")
    line(msp, (8200, 6000), (11400, 6000), "A-STAIR")
    for i in range(1, 10):
        xx = 8200 + i * 320
        line(msp, (xx, 4500), (xx, 6000), "A-STAIR")
        line(msp, (xx, 6000), (xx, 7500), "A-STAIR")
    text(msp, "ЛЕСТНИЦА", 9800, 8000, 190)
    text(msp, "ВЕСТИБЮЛЬ / КОРИДОР", 10600, 7450, 180)

    # Minimal internal zoning marks; no room schedules or areas implied.
    for x in (4050, 13950):
        for y1, y2 in ((350, 2500), (12500, 14650)):
            line(msp, (x, y1), (x, y2), "A-PARTITION")
            line(msp, (x + 100, y1), (x + 100, y2), "A-PARTITION")
    for x1, x2, y in ((4050, 5900, 2500), (13950, 15800, 2500),
                      (4050, 5900, 12500), (13950, 15800, 12500)):
        line(msp, (x1, y), (x2, y), "A-PARTITION")
        line(msp, (x1, y + 100), (x2, y + 100), "A-PARTITION")
    for x, y, value in ((2800, 4400, "КВ. 1"), (15200, 4400, "КВ. 2"),
                        (2800, 10500, "КВ. 3"), (15200, 10500, "КВ. 4")):
        text(msp, value, x, y, 260)
    for x, y in ((5000, 1400), (14900, 1400), (5000, 13600), (14900, 13600)):
        text(msp, "С/У", x, y, 175)
    for x, y in ((2500, 2800), (15500, 2800), (2500, 12200), (15500, 12200)):
        text(msp, "ЖИЛАЯ ЗОНА", x, y, 175)

    dim_h(msp, 0, 18000, 0, -1900, "18000")
    dim_v(msp, 0, 15000, 0, -1800, "15000")
    note_block(msp, [
        "A-101. ПЛАН ТИПОВОГО ЭТАЖА — СХЕМА, М 1:100 (ГЕОМЕТРИЯ 1:1, ММ)",
        "Рабочие габариты 18 000 × 15 000; 4 квартирные зоны показаны условно.",
        "Не проверены площади, инсоляция, доступность и пожарная эвакуация. НЕ ДЛЯ СТРОИТЕЛЬСТВА."
    ])
    doc.saveas(OUT / "A-101_план_типового_этажа.dxf")


def make_elevation():
    doc, msp = document()
    width, floors, storey, parapet = 18000, 12, 3000, 900
    top = floors * storey
    solid_rect(msp, 0, 0, width, top, "A-FACADE")
    for x1, x2 in ((4000, 5500), (10500, 12000)):
        solid_rect(msp, x1, 0, x2, top, "A-FACADE-DARK")
    for f in range(floors + 1):
        y = f * storey
        line(msp, (0, y), (width, y), "A-FLOOR")
    rect(msp, 0, 0, width, top, "A-WALL")
    rect(msp, 0, top, width, top + parapet, "A-WALL")
    line(msp, (0, top + parapet), (width, top + parapet), "A-WALL")
    line(msp, (0, top), (0, top + parapet), "A-WALL")
    line(msp, (width, top), (width, top + parapet), "A-WALL")
    # Repeated windows show rhythm only; they are not a joinery schedule.
    for f in range(floors):
        base = f * storey + 850
        for cx in (1600, 4600, 7600, 10600, 13600, 16600):
            rect(msp, cx - 675, base, cx + 675, base + 1550, "A-WINDOW")
            line(msp, (cx, base), (cx, base + 1550), "A-WINDOW")
            line(msp, (cx - 675, base + 950), (cx + 675, base + 950), "A-WINDOW")
    for i, x in enumerate((0, 6000, 12000, 18000), 1):
        line(msp, (x, -500), (x, top + 1200), "A-AXIS")
        msp.add_circle((x, top + 1600), 300, dxfattribs={"layer": "A-AXIS"})
        text(msp, str(i), x, top + 1600, 210, "A-AXIS")
    for f in range(floors + 1):
        y = f * storey
        line(msp, (-900, y), (width + 900, y), "A-AXIS")
        text(msp, f"+{y / 1000:.3f}", width + 1150, y, 180, "A-ANNO", TextEntityAlignment.LEFT)
    dim_h(msp, 0, width, 0, -1700, "18000")
    dim_v(msp, 0, top + parapet, 0, -1900, "36900")
    note_block(msp, [
        "A-201. ГЛАВНЫЙ ФАСАД — УЧЕБНЫЙ ЭСКИЗ, М 1:100 (ГЕОМЕТРИЯ 1:1, ММ)",
        "Условное допущение: 12 этажей по 3 000 мм; парапет 900 мм; верх +36,900.",
        "Цвет и ритм — по фото-референсу; отделка, окна и узлы не назначены. НЕ ДЛЯ СТРОИТЕЛЬСТВА."
    ])
    doc.saveas(OUT / "A-201_фасад.dxf")


def make_structure():
    doc, msp = document()
    xs, ys = [0, 6000, 12000, 18000], [0, 5000, 10000, 15000]
    axis_grid(msp, xs, ys, 0, 18000, 0, 15000)
    rect(msp, 0, 0, 18000, 15000, "K-SLAB")
    rect(msp, 6000, 4000, 12000, 11000, "K-CORE")
    rect(msp, 6200, 4200, 11800, 10800, "K-CORE")
    text(msp, "МОНОЛИТНОЕ ЯДРО ЖЁСТКОСТИ", 9000, 7700, 260, "K-CORE")
    text(msp, "КОНТУР СХЕМАТИЧЕН", 9000, 7350, 180, "K-CORE")
    for x in xs:
        for y in ys:
            if 6000 <= x <= 12000 and 4000 <= y <= 11000:
                continue
            rect(msp, x - 200, y - 200, x + 200, y + 200, "K-COLUMN")
            line(msp, (x - 300, y), (x + 300, y), "K-COLUMN")
            line(msp, (x, y - 300), (x, y + 300), "K-COLUMN")
    for x in (3000, 15000):
        for y in (2500, 7500, 12500):
            line(msp, (x - 500, y), (x + 500, y), "K-SLAB")
            line(msp, (x + 500, y), (x + 280, y + 140), "K-SLAB")
            line(msp, (x + 500, y), (x + 280, y - 140), "K-SLAB")
    dim_h(msp, 0, 18000, 0, -1900, "18000")
    dim_v(msp, 0, 15000, 0, -1800, "15000")
    note_block(msp, [
        "KR-101. ПРИНЦИПИАЛЬНАЯ СХЕМА НЕСУЩИХ ЭЛЕМЕНТОВ, М 1:100 (ГЕОМЕТРИЯ 1:1, ММ)",
        "Условная сетка 6 000 × 5 000 мм; монолитный каркас и центральное ядро — концепция.",
        "Значки колонн и контур ядра не задают сечения. Нет расчёта, армирования и фундамента. НЕ ДЛЯ СТРОИТЕЛЬСТВА."
    ])
    doc.saveas(OUT / "KR-101_схема_несущих_элементов.dxf")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    make_plan()
    make_elevation()
    make_structure()
    print(f"DXF files written to {OUT}")


if __name__ == "__main__":
    main()
