"""
环绕 chemistry_lab USD 场景虚拟旋转相机，并保存 MP4 预览视频。

必须使用 Isaac Sim 的 Python 运行（与 LabUtopia main.py 相同的环境），例如：

  cd /path/to/LabUtopia
  <ISAAC_SIM_ROOT>/python.sh scripts/orbit_record_chemistry_labs.py

或者使用 headless kit 启动器（具体名称根据安装方式不同可能有所变化）：

  ./python.sh scripts/orbit_record_chemistry_labs.py --headless

本脚本不会下载素材；只会读取 assets/ 目录下已有的 USD 文件。
"""
from __future__ import annotations

import argparse
import os
import sys


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Orbit-record chemistry_lab USD scenes to MP4.")
    p.add_argument(
        "--repo-root",
        type=str,
        default=None,
        help="LabUtopia repo root (parent of assets/). Defaults to cwd.",
    )
    p.add_argument(
        "--output-dir",
        type=str,
        default="outputs/orbit_chemistry_lab",
        help="Directory for MP4 files (created if missing).",
    )
    p.add_argument(
        "--usd",
        type=str,
        default=None,
        help="Single USD path relative to repo root or absolute. If set, only this file is recorded.",
    )
    p.add_argument(
        "--radius",
        type=float,
        default=4.0,
        help="Orbit radius in meters (world units).",
    )
    p.add_argument(
        "--height",
        type=float,
        default=2.2,
        help="Camera Z height above XY plane for orbit center.",
    )
    p.add_argument(
        "--target",
        type=float,
        nargs=3,
        default=(0.0, 0.0, 1.0),
        metavar=("TX", "TY", "TZ"),
        help="Look-at target in world space.",
    )
    p.add_argument("--frames", type=int, default=360, help="Total frames per USD (full orbit = 360).")
    p.add_argument("--fps", type=float, default=30.0, help="Video frame rate.")
    p.add_argument("--resolution", type=int, nargs=2, default=(960, 540), metavar=("W", "H"))
    p.add_argument("--headless", action="store_true", help="Run SimulationApp headless.")
    p.add_argument(
        "--extra-usd",
        type=str,
        action="append",
        default=[],
        help="Additional USD path (relative to repo or absolute); can be passed multiple times.",
    )
    return p.parse_args()


def _default_chemistry_usds(repo_root: str) -> list[str]:
    """Main scene roots under assets/chemistry_lab (skip small SubUSDs)."""
    rel = [
        "assets/chemistry_lab/lab_001/lab_001.usd",
        "assets/chemistry_lab/lab_003/lab_003.usd",
        "assets/chemistry_lab/lab_003/clock.usd",
        "assets/chemistry_lab/hard_task/Scene1_hard.usd",
        "assets/chemistry_lab/hard_task/lab_004.usd",
    ]
    out: list[str] = []
    for r in rel:
        ap = os.path.join(repo_root, r)
        if os.path.isfile(ap):
            out.append(ap)
    return out


def _look_at_quat_wxyz(camera_pos, target, up_hint) -> tuple:
    import numpy as np

    forward = target - camera_pos
    n = np.linalg.norm(forward)
    if n < 1e-9:
        forward = np.array([1.0, 0.0, 0.0])
    else:
        forward = forward / n
    up = np.asarray(up_hint, dtype=float)
    right = np.cross(forward, up)
    rn = np.linalg.norm(right)
    if rn < 1e-6:
        up = np.array([0.0, 1.0, 0.0])
        right = np.cross(forward, up)
        rn = np.linalg.norm(right)
    right = right / rn
    up = np.cross(right, forward)
    up = up / (np.linalg.norm(up) + 1e-12)
    # Camera +Z up, -Z forward (common USD / Isaac camera convention)
    rot = np.column_stack([right, up, -forward])
    # scipy: R.from_matrix -> as_quat is x,y,z,w
    from scipy.spatial.transform import Rotation as R

    q = R.from_matrix(rot).as_quat()
    x, y, z, w = q[0], q[1], q[2], q[3]
    return (w, x, y, z)


def _run_one_capture(
    *,
    usd_abs: str,
    output_mp4: str,
    radius: float,
    height: float,
    target: tuple[float, float, float],
    n_frames: int,
    fps: float,
    resolution: tuple[int, int],
) -> None:
    import cv2
    import numpy as np
    import omni.timeline
    from isaacsim.core.api import World
    from isaacsim.core.utils.stage import add_reference_to_stage
    from isaacsim.sensors.camera import Camera

    from isaacsim.core.utils.extensions import enable_extension

    enable_extension("omni.physx.bundle")

    world = World(stage_units_in_meters=1.0, physics_prim_path="/physicsScene", backend="numpy")

    add_reference_to_stage(usd_path=os.path.abspath(usd_abs), prim_path="/World")

    cam_prim = "/World/OrbitRecorderCamera"
    w, h = resolution[0], resolution[1]
    camera = Camera(
        prim_path=cam_prim,
        name="orbit_recorder",
        frequency=int(max(fps, 1.0)),
        resolution=(w, h),
        translation=np.array([radius, 0.0, height]),
    )
    tgt = np.array(target, dtype=float)
    qw, qx, qy, qz = _look_at_quat_wxyz(np.array([radius, 0.0, height]), tgt, (0.0, 0.0, 1.0))
    camera.set_local_pose(orientation=np.array([qw, qx, qy, qz]), camera_axes="usd")
    camera.set_focal_length(2.0)
    camera.set_clipping_range(near_distance=0.05, far_distance=100.0)

    world.reset()
    camera.initialize()

    timeline = omni.timeline.get_timeline_interface()
    timeline.play()

    for _ in range(15):
        world.step(render=True)

    os.makedirs(os.path.dirname(output_mp4) or ".", exist_ok=True)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(output_mp4, fourcc, fps, (w, h))

    target_np = tgt
    for i in range(n_frames):
        theta = (2.0 * np.pi * i) / max(n_frames, 1)
        pos = np.array([radius * np.cos(theta), radius * np.sin(theta), height], dtype=float)
        qw, qx, qy, qz = _look_at_quat_wxyz(pos, target_np, (0.0, 0.0, 1.0))
        ori = np.array([qw, qx, qy, qz])
        if hasattr(camera, "set_world_pose"):
            camera.set_world_pose(position=pos, orientation=ori, camera_axes="usd")
        else:
            from isaacsim.core.prims import XFormPrim

            XFormPrim(cam_prim).set_world_pose(position=pos, orientation=ori)
        world.step(render=True)
        rgb = camera.get_rgb()
        if rgb is None:
            continue
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        writer.write(bgr)

    writer.release()
    timeline.stop()


def main() -> int:
    args = _parse_args()
    repo_root = os.path.abspath(args.repo_root) if args.repo_root else os.getcwd()

    sim_config = {
        "headless": bool(args.headless),
        "extra_args": ["--/rtx/raytracing/fractionalCutoutOpacity=true"],
    }
    from isaacsim import SimulationApp

    if args.usd:
        usd_list = [
            args.usd
            if os.path.isabs(args.usd)
            else os.path.abspath(os.path.join(repo_root, args.usd))
        ]
    else:
        usd_list = _default_chemistry_usds(repo_root)
        for extra in args.extra_usd:
            p = extra if os.path.isabs(extra) else os.path.abspath(os.path.join(repo_root, extra))
            if os.path.isfile(p) and p not in usd_list:
                usd_list.append(p)

    if not usd_list:
        print("No USD files found. Check --repo-root or paths under assets/chemistry_lab.", file=sys.stderr)
        return 1

    out_dir = os.path.abspath(os.path.join(repo_root, args.output_dir))
    os.makedirs(out_dir, exist_ok=True)

    target_tuple = (float(args.target[0]), float(args.target[1]), float(args.target[2]))
    res_tuple = (int(args.resolution[0]), int(args.resolution[1]))

    for usd_abs in usd_list:
        if not os.path.isfile(usd_abs):
            print(f"Skip missing file: {usd_abs}", file=sys.stderr)
            continue
        base = os.path.splitext(os.path.basename(usd_abs))[0]
        rel_parent = os.path.basename(os.path.dirname(usd_abs))
        out_name = f"{rel_parent}_{base}_orbit.mp4"
        out_path = os.path.join(out_dir, out_name)
        print(f"Recording: {usd_abs} -> {out_path}")
        app = SimulationApp(sim_config)
        try:
            _run_one_capture(
                usd_abs=usd_abs,
                output_mp4=out_path,
                radius=args.radius,
                height=args.height,
                target=target_tuple,
                n_frames=args.frames,
                fps=args.fps,
                resolution=res_tuple,
            )
        finally:
            app.close()

    print(f"Done. Videos under: {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
