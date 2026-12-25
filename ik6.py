"""Danger Animation v6.0 • Analytical 2-Bone Inverse Kinematics, Terrain Foot IK & Look-At."""

import math
import numpy as np
import animations as anim


def _norm(v):
    n = float(np.linalg.norm(v))
    return v / n if n > 1e-7 else np.array([0.0, 1.0, 0.0])


def _rot_from_y_and_pole(axis_y, pole_dir):
    """Build an orthonormal 3x3 rotation matrix whose -Y column points along axis_y."""
    y_col = -_norm(axis_y)
    # Remove component along y_col from pole_dir to get +Z (bending plane normal/forward)
    z_raw = pole_dir - y_col * float(np.dot(pole_dir, y_col))
    if np.linalg.norm(z_raw) < 1e-5:
        fallback = np.array([0.0, 0.0, 1.0]) if abs(y_col[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        z_raw = fallback - y_col * float(np.dot(fallback, y_col))
    z_col = _norm(z_raw)
    x_col = _norm(np.cross(y_col, z_col))
    z_col = _norm(np.cross(x_col, y_col))
    return np.column_stack([x_col, y_col, z_col])


def solve_two_bone(root_pos, target_pos, L1, L2, pole_world, max_stretch=0.998):
    """Exact law-of-cosines 2-bone IK solver returning (mid_pos, end_pos, R1, R2)."""
    to_t = target_pos - root_pos
    dist = float(np.linalg.norm(to_t))
    if dist < 1e-5:
        to_t = np.array([0.0, -1.0, 0.0])
        dist = 1e-5
    dir_t = to_t / dist
    min_d = abs(L1 - L2) + 1e-4
    max_d = (L1 + L2) * max_stretch
    clamped = max(min_d, min(max_d, dist))

    # Bend plane normal using pole vector
    pole_vec = pole_world - root_pos
    bend = pole_vec - dir_t * float(np.dot(pole_vec, dir_t))
    if np.linalg.norm(bend) < 1e-5:
        fb = np.array([0.0, 0.0, 1.0]) if abs(dir_t[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
        bend = fb - dir_t * float(np.dot(fb, dir_t))
    bend = _norm(bend)

    cos_a = max(-1.0, min(1.0, (L1 * L1 + clamped * clamped - L2 * L2) / (2.0 * L1 * clamped)))
    sin_a = math.sqrt(max(0.0, 1.0 - cos_a * cos_a))

    mid_pos = root_pos + (dir_t * cos_a + bend * sin_a) * L1
    end_pos = root_pos + dir_t * clamped
    seg1 = mid_pos - root_pos
    seg2 = end_pos - mid_pos
    R1 = _rot_from_y_and_pole(seg1, bend)
    R2 = _rot_from_y_and_pole(seg2, bend)
    return mid_pos, end_pos, R1, R2


def _blend_mat(R0, R1, w):
    if w <= 0.0:
        return R0
    if w >= 1.0:
        return R1
    # Polar orthogonalization blend (fast, deterministic, artifact-free for small/medium steps)
    M = R0 * (1.0 - w) + R1 * w
    u, _, vt = np.linalg.svd(M)
    R = u @ vt
    if np.linalg.det(R) < 0:
        u[:, -1] *= -1
        R = u @ vt
    return R


def _resolve_target(spec, p, f, default_pos):
    if spec is None:
        return None
    if isinstance(spec, (list, tuple)):
        if spec and isinstance(spec[0], (list, tuple)):
            return np.asarray(anim.track(spec, f), float)
        if len(spec) == 3:
            return np.asarray(spec, float)
    if isinstance(spec, dict) and "actor" in spec:
        other = next((x for x in (p or {}).get("actors", []) if x["name"] == spec["actor"]), None)
        if other is not None:
            ob, os_, _ = anim.skeleton(other, f, _no_ik=True)
            bone = spec.get("bone", "head")
            o, R = ob.get(bone, ob["head"])
            off = np.asarray(spec.get("offset", [0.0, 0.0, 0.0]), float)
            extra = np.array([0.0, 4.0 * os_, 0.0]) if bone == "head" else np.zeros(3)
            return o + R @ extra + off
    return np.asarray(default_pos, float)


def _weight(spec, f):
    if not isinstance(spec, dict):
        return 1.0
    w = spec.get("weight", 1.0)
    if isinstance(w, (list, tuple)):
        return float(max(0.0, min(1.0, anim.track(w, f)[0])))
    return float(max(0.0, min(1.0, w)))


def ground_height(e, x, z, start_y):
    """Query exact solid voxel surface Y underneath (x, z) using native C++ query/raycast."""
    if e is None:
        return None
    ix, iz = int(math.floor(x)), int(math.floor(z))
    top = int(math.floor(start_y + 1.5))
    bot = max(-15, int(math.floor(start_y - 3.0)))
    for iy in range(top, bot - 1, -1):
        try:
            blk = e.query(ix, iy, iz)
        except Exception:
            return None
        if blk and blk != 0:
            # Top surface of solid block iy is at iy + 1.0
            return float(iy + 1.0)
    return None


def apply(actor, b, s, f, p=None, e=None):
    """Apply Look-At, Analytical 2-Bone Limb IK, and Terrain-Aware Foot IK in-place on bones dict `b`."""
    # 1. Head / Torso Look-At constraint
    look = actor.get("lookAt")
    if look:
        if isinstance(look, str):
            look = {"actor": look, "bone": "head"}
        elif isinstance(look, list):
            look = {"target": look}
        w = _weight(look, f)
        if w > 1e-4:
            tgt_spec = look.get("target", look)
            head_o, head_R = b["head"]
            eye = head_o + head_R @ np.array([0.0, 4.0 * s, 0.0])
            tgt = _resolve_target(tgt_spec, p, f, eye + head_R[:, 2])
            if tgt is not None:
                hip_o, T = b["torso"]
                local = T.T @ _norm(tgt - eye)
                yaw = math.degrees(math.atan2(local[0], max(1e-5, local[2])))
                pitch = math.degrees(-math.asin(max(-1.0, min(1.0, local[1]))))
                yaw = max(-72.0, min(72.0, yaw))
                pitch = max(-45.0, min(45.0, pitch))
                torso_share = float(look.get("torsoShare", 0.22)) * w
                if torso_share > 1e-4:
                    T_new = T @ anim.rotation(y=math.radians(yaw * torso_share), x=math.radians(pitch * torso_share * 0.5))
                    b["torso"] = (hip_o, T_new)
                    b["head"] = (hip_o + T_new @ np.array([0.0, 12.0 * s, 0.0]), T_new @ anim.rotation(y=math.radians(yaw * (w - torso_share)), x=math.radians(pitch * (w - torso_share))))
                else:
                    target_R = T @ anim.rotation(y=math.radians(yaw), x=math.radians(pitch))
                    b["head"] = (head_o, _blend_mat(head_R, target_R, w))

    # 2. Analytical 2-Bone Arm & Leg IK
    ik_cfg = actor.get("ik") or {}
    _, T = b["torso"]
    _, R0 = b["body"]
    arm_L1, arm_L2 = 4.0 * s, 5.0 * s
    leg_L1, leg_L2 = 6.0 * s, 6.0 * s

    for side in ("R", "L"):
        key = "hand" + side
        if key in ik_cfg:
            spec = ik_cfg[key]
            w = _weight(spec, f)
            if w > 1e-4:
                root_o, orig_A = b["arm" + side]
                orig_e, orig_B = b["fore" + side]
                orig_hand, _ = b["hand" + side]
                tgt_spec = spec.get("target", spec) if isinstance(spec, dict) else spec
                tgt = _resolve_target(tgt_spec, p, f, orig_hand)
                if tgt is not None:
                    # Elbows naturally bend slightly back & outward
                    sx = -1.0 if side == "R" else 1.0
                    default_pole = root_o + T @ np.array([sx * 0.45, -0.25, -0.95])
                    pole = np.asarray(spec["pole"], float) if isinstance(spec, dict) and "pole" in spec else default_pole
                    mid, end, R1, R2 = solve_two_bone(root_o, tgt, arm_L1, arm_L2, pole)
                    A_new = _blend_mat(orig_A, R1, w)
                    B_new = _blend_mat(orig_B, R2, w)
                    e_new = root_o + A_new @ np.array([0.0, -arm_L1, 0.0])
                    b["arm" + side] = (root_o, A_new)
                    b["fore" + side] = (e_new, B_new)
                    b["hand" + side] = (e_new + B_new @ np.array([0.0, -arm_L2, 0.0]), B_new)
                    b["elbow" + side] = (e_new, _blend_mat(A_new, B_new, 0.5))

    # 3. Leg IK + Optional Terrain-Aware Foot IK
    terrain_ik = bool(actor.get("terrainIK", False))
    for side in ("R", "L"):
        key = "foot" + side
        spec = ik_cfg.get(key)
        if spec is None and not terrain_ik:
            continue
        root_o, orig_A = b["leg" + side]
        orig_e, orig_B = b["shin" + side]
        orig_foot, _ = b["foot" + side]
        w = _weight(spec, f) if spec is not None else 0.9
        tgt = None
        if isinstance(spec, dict) and spec.get("ground") and e is not None:
            gy = ground_height(e, orig_foot[0], orig_foot[2], orig_foot[1])
            if gy is not None:
                tgt = np.array([orig_foot[0], gy + float(spec.get("offsetY", 0.0)), orig_foot[2]])
        elif spec is not None:
            tgt_spec = spec.get("target", spec) if isinstance(spec, dict) else spec
            tgt = _resolve_target(tgt_spec, p, f, orig_foot)
        elif terrain_ik and e is not None:
            gy = ground_height(e, orig_foot[0], orig_foot[2], orig_foot[1])
            if gy is not None and abs(gy - orig_foot[1]) <= 0.85:
                tgt = np.array([orig_foot[0], max(orig_foot[1], gy), orig_foot[2]])
        if tgt is not None and w > 1e-4:
            # Knees bend forward (+Z in body frame)
            default_pole = root_o + R0 @ np.array([0.0, -0.2, 1.2])
            pole = np.asarray(spec["pole"], float) if isinstance(spec, dict) and "pole" in spec else default_pole
            mid, end, R1, R2 = solve_two_bone(root_o, tgt, leg_L1, leg_L2, pole)
            A_new = _blend_mat(orig_A, R1, w)
            B_new = _blend_mat(orig_B, R2, w)
            e_new = root_o + A_new @ np.array([0.0, -leg_L1, 0.0])
            b["leg" + side] = (root_o, A_new)
            b["shin" + side] = (e_new, B_new)
            b["foot" + side] = (e_new + B_new @ np.array([0.0, -leg_L2, 0.0]), B_new)
            b["knee" + side] = (e_new, _blend_mat(A_new, B_new, 0.5))
    return b
