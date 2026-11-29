"""Copertura geometrica del banco, risoluzione per casella e occlusioni simulate."""
from __future__ import annotations

import argparse
from dataclasses import asdict
from pathlib import Path

import chess
import numpy as np

from robochess.game import write_json
from robochess.kinematics import ArmModel
from robochess.reachability import bench_dimensions, reference_profile
from robochess.viewport import chessboard_coordinates
from robochess.virtual_camera import VirtualCamera, VirtualCameraSettings


def measure(profile, settings) -> dict:
    camera = VirtualCamera(profile,settings)
    points = [chessboard_coordinates(profile,x-.5,y-.5) for y in range(9) for x in range(9)]
    shape = np.asarray([settings.width-1,settings.height-1])
    projected,_ = camera.project(np.asarray(points))
    grid = projected.reshape(9,9,2)
    spans = (np.linalg.norm(np.diff(grid,axis=0),axis=2),np.linalg.norm(np.diff(grid,axis=1),axis=2))
    visible_slots = sum(4 <= s.radius
                        and (np.asarray(s.center)-s.radius >= 0).all()
                        and (np.asarray(s.center)+s.radius < shape).all() for s in camera.slots().values())
    return {"width":settings.width,"height":settings.height,"distance_mm":settings.altitude,
            "diagonal_fov":settings.diagonal_fov,"minimum_px_per_square":float(min(m.min() for m in spans)),
            "board_visible":bool((projected>=0).all() and (projected<=shape).all()),
            "visible_slots":int(visible_slots),"footprint_mm":bench_dimensions(profile)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path(".local/camera-040.json"))
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True,exist_ok=True)
    series, masks = {}, {}
    for pitch,label in ((25.,"25"),(35.,"35"),(36.,"B")):
        profile = reference_profile(pitch,"B" if label=="B" else "")
        trials = series[label] = []
        for width,height in ((1280,720),(1920,1080),(2560,1440),(3840,2160)):
            for distance,angle in ((650,65),(650,78),(800,78),(950,78),(800,90)):
                trials.append(measure(profile,VirtualCameraSettings(width=width,height=height,
                                                                    altitude=distance,diagonal_fov=angle)))
        settings = VirtualCameraSettings(width=1920,height=1080,altitude=800,diagonal_fov=78,
                                         overlay_arm=True)
        camera = VirtualCamera(profile,settings)
        model = ArmModel.from_profile(profile)
        empty = camera.render({})
        radius = max(2,round(measure(profile,settings)["minimum_px_per_square"]*.12))
        entries = masks[label] = []
        for site in ("a1","d4","h8"):
            target = (*profile.site_xyz(site)[:2],profile.safe_z)
            result = {"pose":site}
            try:
                pose = model.inverse(target)
            except ValueError as exc:
                result["error"] = str(exc)
            else:
                raster = camera.render({},pose)
                mask = np.any(raster!=empty,axis=2)
                cells = []
                for sq in chess.SQUARES:
                    xyz = chessboard_coordinates(profile,chess.square_file(sq),chess.square_rank(sq))
                    xy,_ = camera.project(xyz)
                    x,y = np.int32(np.round(xy))
                    if 0<=x-radius<x+radius<settings.width and 0<=y-radius<y+radius<settings.height:
                        if mask[y-radius:y+radius+1,x-radius:x+radius+1].mean()>.10:
                            cells.append(chess.square_name(sq))
                result["centers_covered"] = cells
            entries.append(result)
    write_json(args.out,{"provenance":"proiezione geometrica simulata",
                         "mounts":series,"arm_occlusion":masks,"nominal_setup":asdict(settings)})


if __name__ == "__main__":
    main()
