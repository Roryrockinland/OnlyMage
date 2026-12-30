from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET
from typing import Any

_KAPPA = 0.5522847498307936
_TOKEN_RE = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?")


def _fmt(v: float) -> str:
    s = f"{v:.2f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _dist(p0: tuple[float, float], p1: tuple[float, float]) -> float:
    return math.hypot(p1[0] - p0[0], p1[1] - p0[1])


def _point_to_segment_dist(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    if l2 <= 1e-12:
        return _dist(p, a)
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2
    t = max(0.0, min(1.0, t))
    proj = (a[0] + t * dx, a[1] + t * dy)
    return _dist(p, proj)


def _line_intersection(
    p1: tuple[float, float],
    p2: tuple[float, float],
    p3: tuple[float, float],
    p4: tuple[float, float],
) -> tuple[float, float] | None:
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = p3
    x4, y4 = p4
    denom = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    if abs(denom) < 1e-9:
        return None
    px = ((x1 * y2 - y1 * x2) * (x3 - x4) - (x1 - x2) * (x3 * y4 - y3 * x4)) / denom
    py = ((x1 * y2 - y1 * x2) * (y3 - y4) - (y1 - y2) * (x3 * y4 - y3 * x4)) / denom
    return (px, py)


def _parse_svg_path_subpaths(d_attr: str) -> list[dict[str, Any]] | None:
    """
    Parse SVG path `d` into absolute subpaths of L/C/Q segments.
    Returns None if the path contains arcs (A/a) or unparseable syntax so caller leaves it untouched.
    """
    tokens = _TOKEN_RE.findall(d_attr)
    if not tokens:
        return None

    subpaths: list[dict[str, Any]] = []
    cur_segs: list[tuple[Any, ...]] = []
    cur_closed = False

    cx, cy = 0.0, 0.0
    sx, sy = 0.0, 0.0
    last_ctrl: tuple[float, float] | None = None
    last_cmd = ""
    cmd = ""
    i = 0
    n = len(tokens)

    def _next_f() -> float | None:
        nonlocal i
        if i < n and not tokens[i].isalpha():
            val = float(tokens[i])
            i += 1
            return val
        return None

    def _flush() -> None:
        nonlocal cur_segs, cur_closed
        if cur_segs:
            subpaths.append({"segs": cur_segs, "closed": cur_closed})
        cur_segs = []
        cur_closed = False

    while i < n:
        tok = tokens[i]
        if tok.isalpha():
            cmd = tok
            i += 1
            if cmd in ("A", "a"):
                return None  # Preserve existing arcs untouched
            if cmd in ("Z", "z"):
                if cur_segs and _dist((cx, cy), (sx, sy)) > 1e-4:
                    cur_segs.append(("L", (cx, cy), (sx, sy)))
                cx, cy = sx, sy
                cur_closed = True
                _flush()
                last_ctrl = None
                last_cmd = cmd
                continue
        if not cmd:
            return None

        if cmd in ("M", "m"):
            x, y = _next_f(), _next_f()
            if x is None or y is None:
                break
            _flush()
            if cmd == "M":
                cx, cy = x, y
                cmd = "L"
            else:
                cx, cy = cx + x, cy + y
                cmd = "l"
            sx, sy = cx, cy
            last_ctrl = None
            last_cmd = "M"
        elif cmd in ("L", "l"):
            x, y = _next_f(), _next_f()
            if x is None or y is None:
                break
            nx, ny = (x, y) if cmd == "L" else (cx + x, cy + y)
            if _dist((cx, cy), (nx, ny)) > 1e-5:
                cur_segs.append(("L", (cx, cy), (nx, ny)))
            cx, cy = nx, ny
            last_ctrl = None
            last_cmd = cmd
        elif cmd in ("H", "h"):
            x = _next_f()
            if x is None:
                break
            nx = x if cmd == "H" else cx + x
            if abs(nx - cx) > 1e-5:
                cur_segs.append(("L", (cx, cy), (nx, cy)))
            cx = nx
            last_ctrl = None
            last_cmd = cmd
        elif cmd in ("V", "v"):
            y = _next_f()
            if y is None:
                break
            ny = y if cmd == "V" else cy + y
            if abs(ny - cy) > 1e-5:
                cur_segs.append(("L", (cx, cy), (cx, ny)))
            cy = ny
            last_ctrl = None
            last_cmd = cmd
        elif cmd in ("C", "c"):
            vals = [_next_f() for _ in range(6)]
            if any(v is None for v in vals):
                break
            x1, y1, x2, y2, x3, y3 = vals  # type: ignore[misc]
            if cmd == "c":
                x1, y1 = cx + x1, cy + y1
                x2, y2 = cx + x2, cy + y2
                x3, y3 = cx + x3, cy + y3
            cur_segs.append(("C", (cx, cy), (x1, y1), (x2, y2), (x3, y3)))
            last_ctrl = (x2, y2)
            cx, cy = x3, y3
            last_cmd = cmd
        elif cmd in ("S", "s"):
            vals = [_next_f() for _ in range(4)]
            if any(v is None for v in vals):
                break
            x2, y2, x3, y3 = vals  # type: ignore[misc]
            if cmd == "s":
                x2, y2 = cx + x2, cy + y2
                x3, y3 = cx + x3, cy + y3
            if last_cmd in ("C", "c", "S", "s") and last_ctrl is not None:
                x1, y1 = 2.0 * cx - last_ctrl[0], 2.0 * cy - last_ctrl[1]
            else:
                x1, y1 = cx, cy
            cur_segs.append(("C", (cx, cy), (x1, y1), (x2, y2), (x3, y3)))
            last_ctrl = (x2, y2)
            cx, cy = x3, y3
            last_cmd = cmd
        elif cmd in ("Q", "q"):
            vals = [_next_f() for _ in range(4)]
            if any(v is None for v in vals):
                break
            x1, y1, x2, y2 = vals  # type: ignore[misc]
            if cmd == "q":
                x1, y1 = cx + x1, cy + y1
                x2, y2 = cx + x2, cy + y2
            cur_segs.append(("Q", (cx, cy), (x1, y1), (x2, y2)))
            last_ctrl = (x1, y1)
            cx, cy = x2, y2
            last_cmd = cmd
        elif cmd in ("T", "t"):
            vals = [_next_f() for _ in range(2)]
            if any(v is None for v in vals):
                break
            x2, y2 = vals  # type: ignore[misc]
            if cmd == "t":
                x2, y2 = cx + x2, cy + y2
            if last_cmd in ("Q", "q", "T", "t") and last_ctrl is not None:
                x1, y1 = 2.0 * cx - last_ctrl[0], 2.0 * cy - last_ctrl[1]
            else:
                x1, y1 = cx, cy
            cur_segs.append(("Q", (cx, cy), (x1, y1), (x2, y2)))
            last_ctrl = (x1, y1)
            cx, cy = x2, y2
            last_cmd = cmd
        else:
            return None

    _flush()
    return subpaths if subpaths else None


def _flatten_nearly_straight(segs: list[tuple[Any, ...]], tol: float = 0.45) -> tuple[list[tuple[Any, ...]], int]:
    """Convert cubic/quadratic Bézier segments that barely deviate from a straight chord into crisp L segments."""
    out: list[tuple[Any, ...]] = []
    flattened = 0
    for seg in segs:
        kind = seg[0]
        if kind == "C":
            _, p0, c1, c2, p1 = seg
            if max(_point_to_segment_dist(c1, p0, p1), _point_to_segment_dist(c2, p0, p1)) <= tol:
                out.append(("L", p0, p1))
                flattened += 1
                continue
        elif kind == "Q":
            _, p0, c1, p1 = seg
            if _point_to_segment_dist(c1, p0, p1) <= tol:
                out.append(("L", p0, p1))
                flattened += 1
                continue
        out.append(seg)
    return out, flattened


def _merge_collinear(segs: list[tuple[Any, ...]], closed: bool, tol: float = 0.35) -> list[tuple[Any, ...]]:
    """Merge consecutive collinear straight segments to eliminate redundant mid-edge nodes."""
    if len(segs) < 2:
        return segs
    out: list[tuple[Any, ...]] = [segs[0]]
    for seg in segs[1:]:
        prev = out[-1]
        if prev[0] == "L" and seg[0] == "L":
            p0, p1, p2 = prev[1], prev[2], seg[2]
            v1x, v1y = p1[0] - p0[0], p1[1] - p0[1]
            v2x, v2y = p2[0] - p1[0], p2[1] - p1[1]
            if (v1x * v2x + v1y * v2y) > 0 and _point_to_segment_dist(p1, p0, p2) <= tol:
                out[-1] = ("L", p0, p2)
                continue
        out.append(seg)

    # Check wrap-around merge on closed subpaths
    if closed and len(out) >= 3 and out[0][0] == "L" and out[-1][0] == "L":
        p0, p1, p2 = out[-1][1], out[-1][2], out[0][2]
        v1x, v1y = p1[0] - p0[0], p1[1] - p0[1]
        v2x, v2y = p2[0] - p1[0], p2[1] - p1[1]
        if (v1x * v2x + v1y * v2y) > 0 and _point_to_segment_dist(p1, p0, p2) <= tol:
            out[0] = ("L", p0, p2)
            out.pop()
    return out


def _unbevel_corners(
    segs: list[tuple[Any, ...]],
    closed: bool,
    bevel_max_px: float = 2.6,
    min_arm_px: float = 3.5,
) -> tuple[list[tuple[Any, ...]], int]:
    """
    Collapse tiny 1-2.6px pixel-staircase chamfers between two straight lines meeting at 55°-125°
    into a single razor-sharp mathematical corner vertex (Vectorizer.ai signature corner sharpening).
    """
    n = len(segs)
    if n < 3:
        return segs, 0

    work = list(segs)
    sharpened = 0
    idx = 0
    max_iters = n * 2
    iters = 0

    while idx < len(work) and iters < max_iters and len(work) >= 3:
        iters += 1
        m = len(work)
        if not closed and (idx == 0 or idx == m - 1):
            idx += 1
            continue

        prev_i = (idx - 1) % m
        next_i = (idx + 1) % m
        s_prev = work[prev_i]
        s_mid = work[idx]
        s_next = work[next_i]

        if s_prev[0] == "L" and s_mid[0] == "L" and s_next[0] == "L":
            p_prev, a = s_prev[1], s_prev[2]
            b, p_next = s_next[1], s_next[2]
            mid_len = _dist(a, b)
            arm1 = _dist(p_prev, a)
            arm2 = _dist(b, p_next)

            if 0.05 < mid_len <= bevel_max_px and arm1 >= min_arm_px and arm2 >= min_arm_px:
                v1x, v1y = (a[0] - p_prev[0]) / arm1, (a[1] - p_prev[1]) / arm1
                v2x, v2y = (p_next[0] - b[0]) / arm2, (p_next[1] - b[1]) / arm2
                dot = max(-1.0, min(1.0, v1x * v2x + v1y * v2y))
                angle_deg = math.degrees(math.acos(dot))
                if 55.0 <= angle_deg <= 125.0:
                    inter = _line_intersection(p_prev, a, b, p_next)
                    if inter is not None:
                        if _dist(inter, a) <= bevel_max_px * 1.65 and _dist(inter, b) <= bevel_max_px * 1.65:
                            work[prev_i] = ("L", p_prev, inter)
                            work[next_i] = ("L", inter, p_next)
                            work.pop(idx)
                            sharpened += 1
                            continue
        idx += 1

    return work, sharpened


def _snap_axes(segs: list[tuple[Any, ...]], closed: bool, max_deg: float = 1.5) -> tuple[list[tuple[Any, ...]], int]:
    """Snap nearly horizontal or vertical straight edges cleanly onto exact H/V axes."""
    if not segs:
        return segs, 0
    sin_lim = math.sin(math.radians(max_deg))
    work = list(segs)
    snapped = 0
    m = len(work)

    def _update_start(seg: tuple[Any, ...], new_p0: tuple[float, float]) -> tuple[Any, ...]:
        if seg[0] == "L":
            return ("L", new_p0, seg[2])
        if seg[0] == "Q":
            return ("Q", new_p0, seg[2], seg[3])
        if seg[0] == "C":
            return ("C", new_p0, seg[2], seg[3], seg[4])
        return seg

    for i in range(m):
        seg = work[i]
        if seg[0] != "L":
            continue
        p0, p1 = seg[1], seg[2]
        length = _dist(p0, p1)
        if length < 4.0:
            continue
        dx = abs(p1[0] - p0[0])
        dy = abs(p1[1] - p0[1])
        new_p1: tuple[float, float] | None = None
        if dy > 1e-4 and dy <= 1.25 and (dy / length) <= sin_lim:
            new_p1 = (p1[0], p0[1])
        elif dx > 1e-4 and dx <= 1.25 and (dx / length) <= sin_lim:
            new_p1 = (p0[0], p1[1])

        if new_p1 is not None:
            work[i] = ("L", p0, new_p1)
            next_i = (i + 1) % m if closed else i + 1
            if next_i < m:
                work[next_i] = _update_start(work[next_i], new_p1)
            snapped += 1

    return work, snapped


def _sample_subpath_points(segs: list[tuple[Any, ...]], steps_per_curve: int = 8) -> list[tuple[float, float]]:
    pts: list[tuple[float, float]] = []
    for seg in segs:
        kind = seg[0]
        if kind == "L":
            pts.append(seg[1])
        elif kind == "Q":
            _, p0, c1, p1 = seg
            for k in range(steps_per_curve):
                t = k / steps_per_curve
                mt = 1.0 - t
                x = mt * mt * p0[0] + 2 * mt * t * c1[0] + t * t * p1[0]
                y = mt * mt * p0[1] + 2 * mt * t * c1[1] + t * t * p1[1]
                pts.append((x, y))
        elif kind == "C":
            _, p0, c1, c2, p1 = seg
            for k in range(steps_per_curve):
                t = k / steps_per_curve
                mt = 1.0 - t
                x = mt**3 * p0[0] + 3 * mt**2 * t * c1[0] + 3 * mt * t**2 * c2[0] + t**3 * p1[0]
                y = mt**3 * p0[1] + 3 * mt**2 * t * c1[1] + 3 * mt * t**2 * c2[1] + t**3 * p1[1]
                pts.append((x, y))
    return pts


def _try_fit_ellipse_subpath(segs: list[tuple[Any, ...]], closed: bool) -> list[tuple[Any, ...]] | None:
    """
    Detect lumpy closed circular/elliptical curves and replace them with an exact
    4-segment symmetric cubic Bézier circle/ellipse (kappa = 0.55228475).
    """
    if not closed or len(segs) < 4:
        return None
    pts = _sample_subpath_points(segs, steps_per_curve=6)
    n = len(pts)
    if n < 12:
        return None

    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    w = max_x - min_x
    h = max_y - min_y
    if w < 8.0 or h < 8.0:
        return None

    # Shoelace area & perimeter
    area2 = 0.0
    perim = 0.0
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        area2 += x0 * y1 - x1 * y0
        perim += math.hypot(x1 - x0, y1 - y0)
    area = abs(area2) * 0.5
    if area < 25.0 or perim < 16.0:
        return None

    cx = (min_x + max_x) * 0.5
    cy = (min_y + max_y) * 0.5
    rx = w * 0.5
    ry = h * 0.5
    aspect = w / h

    # Check ellipse normalized radial deviation and area fidelity
    expected_area = math.pi * rx * ry
    if abs(area - expected_area) / expected_area > 0.042:
        return None

    max_err = 0.0
    for x, y in pts:
        nr = math.hypot((x - cx) / rx, (y - cy) / ry)
        err = abs(nr - 1.0)
        if err > max_err:
            max_err = err
            if max_err > 0.036:
                return None

    # If nearly circular, lock rx == ry to a true mathematical circle
    if 0.94 <= aspect <= 1.06:
        r = (rx + ry) * 0.5
        rx = ry = r

    # Preserve original winding direction (CW vs CCW) for fill-rule safety
    ccw = area2 < 0
    kx = _KAPPA * rx
    ky = _KAPPA * ry
    p_top = (cx, cy - ry)
    p_right = (cx + rx, cy)
    p_bot = (cx, cy + ry)
    p_left = (cx - rx, cy)

    if not ccw:
        return [
            ("C", p_top, (cx + kx, cy - ry), (cx + rx, cy - ky), p_right),
            ("C", p_right, (cx + rx, cy + ky), (cx + kx, cy + ry), p_bot),
            ("C", p_bot, (cx - kx, cy + ry), (cx - rx, cy + ky), p_left),
            ("C", p_left, (cx - rx, cy - ky), (cx - kx, cy - ry), p_top),
        ]
    return [
        ("C", p_top, (cx - kx, cy - ry), (cx - rx, cy - ky), p_left),
        ("C", p_left, (cx - rx, cy + ky), (cx - kx, cy + ry), p_bot),
        ("C", p_bot, (cx + kx, cy + ry), (cx + rx, cy + ky), p_right),
        ("C", p_right, (cx + rx, cy - ky), (cx + kx, cy - ry), p_top),
    ]


def _serialize_subpaths(subpaths: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for sp in subpaths:
        segs = sp["segs"]
        if not segs:
            continue
        start = segs[0][1]
        parts.append(f"M{_fmt(start[0])} {_fmt(start[1])}")
        for seg in segs:
            kind = seg[0]
            if kind == "L":
                p0, p1 = seg[1], seg[2]
                if abs(p1[1] - p0[1]) < 1e-4:
                    parts.append(f"H{_fmt(p1[0])}")
                elif abs(p1[0] - p0[0]) < 1e-4:
                    parts.append(f"V{_fmt(p1[1])}")
                else:
                    parts.append(f"L{_fmt(p1[0])} {_fmt(p1[1])}")
            elif kind == "Q":
                _, _, c1, p1 = seg
                parts.append(f"Q{_fmt(c1[0])} {_fmt(c1[1])} {_fmt(p1[0])} {_fmt(p1[1])}")
            elif kind == "C":
                _, _, c1, c2, p1 = seg
                parts.append(
                    f"C{_fmt(c1[0])} {_fmt(c1[1])} {_fmt(c2[0])} {_fmt(c2[1])} {_fmt(p1[0])} {_fmt(p1[1])}"
                )
        if sp["closed"]:
            parts.append("Z")
    return " ".join(parts)


def _normalize_fill_color(elem: ET.Element) -> str:
    fill = (elem.get("fill") or "").strip().lower()
    if not fill and elem.get("style"):
        m = re.search(r"fill\s*:\s*([^;]+)", elem.get("style") or "")
        if m:
            fill = m.group(1).strip().lower()
    return fill or "none"


def refine_svg_geometry(
    svg_text: str,
    *,
    flatten_lines: bool = True,
    unbevel_corners: bool = True,
    snap_axes: bool = True,
    fit_circles: bool = True,
    group_by_color: bool = True,
    flatten_tol: float = 0.45,
    bevel_max_px: float = 2.6,
    axis_snap_deg: float = 1.5,
) -> tuple[str, dict[str, Any]]:
    """
    Pure-math post-trace SVG geometry refinement (zero AI overhead, MIT-safe):
    - Flattens near-straight Bézier segments into crisp L/H/V lines.
    - Un-bevels pixel-staircase micro-chamfers into sharp corners.
    - Snaps near-axis edges to exact horizontal/vertical coordinates.
    - Replaces lumpy closed circles/ellipses with exact 4-arc kappa Béziers.
    - Groups contiguous same-color paths into named <g> color layers (preserving exact z-order).
    """
    stats = {
        "lines_flattened": 0,
        "corners_sharpened": 0,
        "axes_snapped": 0,
        "circles_fitted": 0,
        "color_groups": 0,
    }
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError:
        return svg_text, stats

    for elem in root.iter():
        tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
        if tag != "path":
            continue
        d_attr = (elem.get("d") or "").strip()
        if not d_attr:
            continue
        subpaths = _parse_svg_path_subpaths(d_attr)
        if not subpaths:
            continue

        new_subpaths: list[dict[str, Any]] = []
        changed = False
        for sp in subpaths:
            segs = sp["segs"]
            closed = sp["closed"]

            if fit_circles and closed:
                fitted = _try_fit_ellipse_subpath(segs, closed)
                if fitted is not None:
                    new_subpaths.append({"segs": fitted, "closed": True})
                    stats["circles_fitted"] += 1
                    changed = True
                    continue

            if flatten_lines:
                segs, n_flat = _flatten_nearly_straight(segs, tol=flatten_tol)
                if n_flat:
                    stats["lines_flattened"] += n_flat
                    changed = True
                segs = _merge_collinear(segs, closed=closed)

            if unbevel_corners:
                segs, n_sharp = _unbevel_corners(segs, closed=closed, bevel_max_px=bevel_max_px)
                if n_sharp:
                    stats["corners_sharpened"] += n_sharp
                    changed = True

            if snap_axes:
                segs, n_axis = _snap_axes(segs, closed=closed, max_deg=axis_snap_deg)
                if n_axis:
                    stats["axes_snapped"] += n_axis
                    changed = True

            new_subpaths.append({"segs": segs, "closed": closed})

        if changed:
            elem.set("d", _serialize_subpaths(new_subpaths))

    # Z-order-safe contiguous color layer grouping for CorelDRAW / Illustrator / Inkscape workflows
    if group_by_color:
        children = list(root)
        path_children = [
            c for c in children if (c.tag.split("}")[-1] if "}" in c.tag else c.tag) == "path"
        ]
        if len(path_children) >= 2:
            ns_prefix = root.tag[: root.tag.find("}") + 1] if "}" in root.tag else ""
            new_children: list[ET.Element] = []
            run_color: str | None = None
            run_elems: list[ET.Element] = []
            group_idx = 0

            def _flush_run() -> None:
                nonlocal run_color, run_elems, group_idx
                if not run_elems:
                    return
                if len(run_elems) >= 2 and run_color and run_color != "none":
                    group_idx += 1
                    safe_c = re.sub(r"[^a-zA-Z0-9#_-]", "", run_color)
                    g = ET.Element(
                        f"{ns_prefix}g",
                        {"id": f"color_{group_idx}_{safe_c}", "data-color": run_color},
                    )
                    for el in run_elems:
                        g.append(el)
                    new_children.append(g)
                else:
                    new_children.extend(run_elems)
                run_color = None
                run_elems = []

            for child in children:
                ctag = child.tag.split("}")[-1] if "}" in child.tag else child.tag
                if ctag == "path":
                    cfill = _normalize_fill_color(child)
                    if run_color == cfill:
                        run_elems.append(child)
                    else:
                        _flush_run()
                        run_color = cfill
                        run_elems = [child]
                else:
                    _flush_run()
                    new_children.append(child)
            _flush_run()

            if group_idx > 0:
                for child in children:
                    root.remove(child)
                for child in new_children:
                    root.append(child)
                stats["color_groups"] = group_idx

    return ET.tostring(root, encoding="unicode"), stats


def extract_svg_palette(svg_text: str) -> list[dict[str, Any]]:
    """Extract unique fill colors and path counts from SVG for interactive Palette Recolor/Hide UI."""
    counts: dict[str, int] = {}
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError:
        return []
    for elem in root.iter():
        tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
        if tag != "path":
            continue
        col = _normalize_fill_color(elem)
        if col and col != "none":
            counts[col] = counts.get(col, 0) + 1
    return [{"color": c, "count": n} for c, n in sorted(counts.items(), key=lambda kv: -kv[1])]


def apply_seam_seal(svg_text: str, stroke_width: float = 0.25) -> str:
    """Add microscopic same-color stroke to filled paths to eliminate sub-pixel anti-alias hairline gaps."""
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError:
        return svg_text
    sw_str = _fmt(max(0.05, min(1.5, float(stroke_width))))
    for elem in root.iter():
        tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
        if tag != "path":
            continue
        col = _normalize_fill_color(elem)
        if col and col != "none":
            elem.set("stroke", col)
            elem.set("stroke-width", sw_str)
            elem.set("stroke-linejoin", "round")
    return ET.tostring(root, encoding="unicode")


def crop_svg_tight_viewbox(svg_text: str, pad_px: float = 2.0) -> tuple[str, bool]:
    """Tightly crop SVG viewBox to actual path bounds (with clean padding) so logos import neatly into CorelDRAW/Illustrator."""
    try:
        root = ET.fromstring(svg_text)
    except ET.ParseError:
        return svg_text, False

    xs: list[float] = []
    ys: list[float] = []
    for elem in root.iter():
        tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
        if tag != "path":
            continue
        d_attr = (elem.get("d") or "").strip()
        if not d_attr:
            continue
        tx, ty = 0.0, 0.0
        tr = elem.get("transform") or ""
        if tr:
            tm = re.search(r"translate\(\s*([+-]?[\d.]+)(?:[\s,]+([+-]?[\d.]+))?\s*\)", tr)
            if tm:
                tx = float(tm.group(1))
                ty = float(tm.group(2) or 0.0)
        subpaths = _parse_svg_path_subpaths(d_attr)
        if not subpaths:
            return svg_text, False
        for sp in subpaths:
            for seg in sp["segs"]:
                for pt in seg[1:]:
                    if isinstance(pt, tuple) and len(pt) == 2:
                        xs.append(pt[0] + tx)
                        ys.append(pt[1] + ty)

    if not xs or not ys:
        return svg_text, False

    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    bw = max_x - min_x
    bh = max_y - min_y
    if bw < 2.0 or bh < 2.0:
        return svg_text, False

    pad = max(0.0, float(pad_px))
    vx = min_x - pad
    vy = min_y - pad
    vw = bw + 2.0 * pad
    vh = bh + 2.0 * pad
    root.set("viewBox", f"{_fmt(vx)} {_fmt(vy)} {_fmt(vw)} {_fmt(vh)}")
    root.set("width", _fmt(vw))
    root.set("height", _fmt(vh))
    return ET.tostring(root, encoding="unicode"), True
