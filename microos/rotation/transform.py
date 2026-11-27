"""Rotation maths shared by rendering, touch and mouse handling (Part 3 / Part 8).

Terminology
  physical : pixel coordinates of the panel in its native scan-out orientation
  logical  : coordinates of the UI as the user sees it after rotation
  rotation : clockwise degrees the UI is rotated relative to the panel (0/90/180/270)

Touchscreens are glued to the panel, so touch points arrive in *physical*
space and are converted with phys_to_logical().  A mouse moves in the user's
frame, so relative mouse motion is applied directly in *logical* space.
"""
import pygame

VALID = (0, 90, 180, 270)


def norm(rotation):
    r = int(rotation) % 360
    return r if r in VALID else 0


def logical_size(phys_size, rotation):
    w, h = phys_size
    return (h, w) if norm(rotation) in (90, 270) else (w, h)


def logical_to_phys(x, y, phys_size, rotation):
    pw, ph = phys_size
    r = norm(rotation)
    if r == 0:
        return x, y
    if r == 90:
        return pw - 1 - y, x
    if r == 180:
        return pw - 1 - x, ph - 1 - y
    return y, ph - 1 - x  # 270


def phys_to_logical(px, py, phys_size, rotation):
    pw, ph = phys_size
    r = norm(rotation)
    if r == 0:
        return px, py
    if r == 90:
        return py, pw - 1 - px
    if r == 180:
        return pw - 1 - px, ph - 1 - py
    return ph - 1 - py, px  # 270


def rotate_surface(surface, rotation):
    """Rotate a logical canvas into physical orientation (clockwise)."""
    r = norm(rotation)
    if r == 0:
        return surface
    return pygame.transform.rotate(surface, -r)


def compose_touch(nx, ny, swap_xy=False, invert_x=False, invert_y=False, matrix=None):
    """Apply panel orientation fixes and calibration to a normalised touch point (0..1)."""
    if swap_xy:
        nx, ny = ny, nx
    if invert_x:
        nx = 1.0 - nx
    if invert_y:
        ny = 1.0 - ny
    if matrix:
        a, b, c, d, e, f = matrix
        nx, ny = a * nx + b * ny + c, d * nx + e * ny + f
    return min(max(nx, 0.0), 1.0), min(max(ny, 0.0), 1.0)


def solve_affine(raw_points, target_points):
    """Least-squares affine calibration from >=3 raw->target normalised point pairs.

    Returns [a, b, c, d, e, f] such that target = (a*x+b*y+c, d*x+e*y+f).
    """
    n = len(raw_points)
    if n < 3:
        raise ValueError("need at least 3 points")
    # normal equations: (A^T A) p = A^T t, A rows = [x, y, 1]
    s = [[0.0] * 3 for _ in range(3)]
    tx = [0.0] * 3
    ty = [0.0] * 3
    for (x, y), (u, v) in zip(raw_points, target_points):
        row = (x, y, 1.0)
        for i in range(3):
            for j in range(3):
                s[i][j] += row[i] * row[j]
            tx[i] += row[i] * u
            ty[i] += row[i] * v
    abc = _solve3(s, tx)
    def_ = _solve3(s, ty)
    return [abc[0], abc[1], abc[2], def_[0], def_[1], def_[2]]


def _solve3(m, b):
    # Gaussian elimination with partial pivoting on a 3x3 system
    a = [row[:] + [b[i]] for i, row in enumerate(m)]
    for col in range(3):
        piv = max(range(col, 3), key=lambda r: abs(a[r][col]))
        if abs(a[piv][col]) < 1e-12:
            raise ValueError("calibration points are degenerate (collinear)")
        a[col], a[piv] = a[piv], a[col]
        for r in range(3):
            if r != col:
                f = a[r][col] / a[col][col]
                for c in range(col, 4):
                    a[r][c] -= f * a[col][c]
    return [a[i][3] / a[i][i] for i in range(3)]
