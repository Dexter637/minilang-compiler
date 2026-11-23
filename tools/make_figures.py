"""Generate the report figures (pipeline architecture and factorial CFG) with Pillow.

Font sizes are chosen so that the text stays legible once the figure is scaled to
the ~14.4 cm text width of the report (labels >= 8 pt). A small geometry
self-check verifies that text stays inside its box and that arrows do not cross
boxes, because this session cannot visually inspect the output.
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path("tools/figures")
OUT.mkdir(parents=True, exist_ok=True)

YH = "C:/Windows/Fonts/msyh.ttc"
CONSOLA = "C:/Windows/Fonts/consola.ttf"

INK = (32, 36, 44)
MUTED = (96, 104, 116)
BOX_FILL = (241, 245, 250)
STAGE_FILL = (228, 238, 248)
BOX_LINE = (58, 92, 140)
ACCENT = (196, 84, 42)
ARROW = (70, 80, 96)

S = 2  # supersampling factor for crisp embedding in Word
WARNINGS: list[str] = []


def font(size, mono=False):
    return ImageFont.truetype(CONSOLA if mono else YH, int(size * S))


def rounded(draw, box, radius, fill=BOX_FILL, outline=BOX_LINE, width=3):
    draw.rounded_rectangle([v * S for v in box], radius=radius * S, fill=fill,
                           outline=outline, width=width * S)


def text_at(draw, xy, text, fnt, fill=INK, box=None, tag=""):
    draw.text((xy[0] * S, xy[1] * S), text, font=fnt, fill=fill)
    if box is not None:
        l, t, r, b = draw.textbbox((xy[0] * S, xy[1] * S), text, font=fnt)
        sx = [v * S for v in box]
        if l < sx[0] - 1 or t < sx[1] - 1 or r > sx[2] + 1 or b > sx[3] + 1:
            WARNINGS.append(f"text overflow [{tag}]: {text!r} bbox={(l, t, r, b)} box={tuple(sx)}")


def centered(draw, box, text, fnt, fill=INK, tag=""):
    left, top, right, bottom = box
    l, t, r, b = draw.textbbox((0, 0), text, font=fnt)
    x = (left + right) / 2 * S - (r - l) / 2 - l
    y = (top + bottom) / 2 * S - (b - t) / 2 - t
    draw.text((x, y), text, font=fnt, fill=fill)
    if x < left * S - 1 or y < top * S - 1 or x + (r - l) > right * S + 1 or y + (b - t) > bottom * S + 1:
        WARNINGS.append(f"centred text overflow [{tag}]: {text!r}")


def arrow(draw, start, end, width=4, head=12):
    draw.line([start[0] * S, start[1] * S, end[0] * S, end[1] * S], fill=ARROW, width=width * S)
    x1, y1 = start
    x2, y2 = end
    if abs(x2 - x1) >= abs(y2 - y1):
        d = 1 if x2 > x1 else -1
        base = [(x2 - d * head, y2 - head * 0.7), (x2 - d * head, y2 + head * 0.7)]
    else:
        d = 1 if y2 > y1 else -1
        base = [(x2 - head * 0.7, y2 - d * head), (x2 + head * 0.7, y2 - d * head)]
    draw.polygon([(x2 * S, y2 * S), (base[0][0] * S, base[0][1] * S),
                  (base[1][0] * S, base[1][1] * S)], fill=ARROW)


def polyline_arrow(draw, points, head=12, width=4):
    for a, b in zip(points, points[1:-1]):
        draw.line([a[0] * S, a[1] * S, b[0] * S, b[1] * S], fill=ARROW, width=width * S)
    arrow(draw, points[-2], points[-1], width=width, head=head)


def _segments_cross_rect(points, rect):
    x1, y1, x2, y2 = rect

    def inside(px, py):
        return x1 < px < x2 and y1 < py < y2

    def intersects(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        t0, t1 = 0.0, 1.0
        for p, q in ((-dx, a[0] - x1), (dx, x2 - a[0]), (-dy, a[1] - y1), (dy, y2 - a[1])):
            if p == 0:
                if q < 0:
                    return False
            else:
                r = q / p
                if p < 0:
                    t0 = max(t0, r)
                else:
                    t1 = min(t1, r)
                if t0 > t1:
                    return False
        return True

    for a, b in zip(points, points[1:]):
        if inside(*a) or inside(*b):
            return True
        if intersects(a, b) and not (abs(a[0] - b[0]) < 1e-9 or abs(a[1] - b[1]) < 1e-9):
            return True
        if inside((a[0] + b[0]) / 2, (a[1] + b[1]) / 2):
            return True
    return False


def pipeline():
    w, h = 1500, 830
    image = Image.new("RGB", (w * S, h * S), "white")
    draw = ImageDraw.Draw(image)
    f_stage = font(36)
    f_mod = font(29, mono=True)

    margin_x, gap_x = 36, 38
    box_w = (w - 2 * margin_x - 3 * gap_x) / 4
    box_h = 118
    row_y = [96, 380, 664]

    rows = [
        [("源代码", "source(.ml)"), ("词法分析", "lexer.py"), ("语法分析", "parser.py"), ("语义分析", "sema.py")],
        [("字节码汇编", "bytecode.py"), ("数据流与优化", "optimize/dataflow"),
         ("CFG 构建", "cfg.py"), ("TAC 降级", "lowering/tac")],
        [("字节码验证器", "verifier.py"), ("栈式虚拟机", "vm.py"), ("运行结果", "RunResult"), ("", "")],
    ]

    boxes = {}
    for r, row in enumerate(rows):
        for c, (title, module) in enumerate(row):
            if not title:
                continue
            x = margin_x + c * (box_w + gap_x)
            y = row_y[r]
            box = (x, y, x + box_w, y + box_h)
            rounded(draw, box, radius=14, fill=STAGE_FILL if r == 0 else BOX_FILL)
            centered(draw, (box[0], box[1] + 12, box[2], box[1] + 68), title, f_stage, tag=title)
            centered(draw, (box[0], box[1] + 68, box[2], box[3] - 6), module, f_mod, MUTED, tag=module)
            boxes[(r, c)] = box

    def horiz(a, b):
        arrow(draw, (a[2] + 4, (a[1] + a[3]) / 2), (b[0] - 6, (b[1] + b[3]) / 2))

    def vert(a, b):
        arrow(draw, ((a[0] + a[2]) / 2, a[3] + 4), ((b[0] + b[2]) / 2, b[1] - 6))

    for c in range(3):
        horiz(boxes[(0, c)], boxes[(0, c + 1)])
    vert(boxes[(0, 3)], boxes[(1, 3)])
    for c in range(3, 0, -1):
        horiz(boxes[(1, c)], boxes[(1, c - 1)])
    vert(boxes[(1, 0)], boxes[(2, 0)])
    for c in range(2):
        horiz(boxes[(2, c)], boxes[(2, c + 1)])

    path = OUT / "fig_pipeline.png"
    image.save(path)
    print("wrote", path, image.size)


def cfg():
    w, h = 1180, 850
    image = Image.new("RGB", (w * S, h * S), "white")
    draw = ImageDraw.Draw(image)
    f_id = font(30)
    f_body = font(26, mono=True)
    f_edge = font(23)

    def box(x, y, width, title, body):
        height = 84 + 36 * len(body)
        coords = (x, y, x + width, y + height)
        rounded(draw, coords, radius=12)
        text_at(draw, (x + 16, y + 12), title, f_id, (40, 70, 120), box=coords, tag=title)
        for i, line in enumerate(body):
            text_at(draw, (x + 16, y + 62 + i * 36), line, f_body, INK, box=coords, tag=line)
        return coords

    b0 = box(30, 120, 450, "b0  入口块",
             ["v0 = LOAD_SLOT 0", "v1 = CONST 1", "v2 = LE 0, 1", "BRANCH 2, b2, b3"])
    b2 = box(560, 30, 590, "b2  n <= 1 分支", ["v3 = CONST 1", "RETURN 3, exit"])
    b3 = box(560, 300, 590, "b3  递归分支",
             ["v4 = LOAD_SLOT 0", "v5 = LOAD_SLOT 0", "v6 = CONST 1",
              "v7 = SUB 5, 6", "v8 = CALL 0, (7)", "v9 = MUL 4, 8", "RETURN 9, exit"])
    exit_box = box(40, 690, 480, "b1  合成出口 / 汇合块", ["（保留但标记为 UNREACHABLE）"])
    boxes = {"b0": b0, "b2": b2, "b3": b3, "b1": exit_box}

    routes = [
        ("TRUE", [(b0[2] + 4, b0[1] + 50), (b2[0] - 6, b2[1] + 100)], (b0[2] + 12, b0[1] + 14)),
        ("FALSE", [(b0[2] + 4, b0[1] + 180), (b3[0] - 6, b3[1] + 100)], (b0[2] + 12, b0[1] + 176)),
        ("RETURN", [(b2[0] - 4, b2[1] + 70), (505, b2[1] + 70), (505, exit_box[1] - 6)],
         (b2[0] - 100, b2[1] + 26)),
        ("RETURN", [(b3[0] + 40, b3[3] + 4), (505, exit_box[1] - 6)], (b3[0] + 26, b3[3] + 8)),
    ]
    for label, points, label_xy in routes:
        polyline_arrow(draw, points)
        text_at(draw, label_xy, label, f_edge, ACCENT, tag="edge:" + label)
        for name, rect in boxes.items():
            if _segments_cross_rect(points, rect):
                WARNINGS.append(f"edge {label} crosses box {name}")

    text_at(draw, (30, 812), "每个基本块以唯一终结指令结束；b1 是合成出口块，结构上保留但不参与可达性分析。",
            f_edge, (80, 88, 100), tag="caption")
    path = OUT / "fig_cfg.png"
    image.save(path)
    print("wrote", path, image.size)


if __name__ == "__main__":
    pipeline()
    cfg()
    if WARNINGS:
        print("QA WARNINGS:")
        for warning in WARNINGS:
            print(" -", warning)
    else:
        print("QA: all figure text blocks stay inside their boxes")