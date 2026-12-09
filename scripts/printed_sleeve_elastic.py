"""Screen a standard Overhead sleeve under normalized elastic axial traction."""
from __future__ import annotations

import argparse
from hashlib import sha256
from itertools import permutations, product
import json
from math import ceil, sqrt
from pathlib import Path

import numpy as np

from robochess.robotics.printed_cad import box, cad_backend


TRACTION_MPA = 1.
MODULUS_MPA = 1000.
POISSON = .30


def steps(stations, size):
    return np.concatenate([
        np.linspace(start, end, ceil((end - start) / size), endpoint=False)
        for start, end in zip(stations, stations[1:])
    ] + [np.array(stations[-1:])])


def mesh_octant(length, outer, size, slotted):
    half, rim, bore = length / 2, outer / 2, outer / 2 - 5.
    near, far = half - 23., half - 13.
    # Shared breakpoints resolve the slot faces, nominal wall and fixed probe band.
    axes = (steps((0., near, far, half), size),
            steps((0., 5., 5.5, 7., bore, rim), size),
            steps((0., bore, rim), size))
    shape = tuple(len(axis) for axis in axes)
    nodes = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, 3)
    cells = []
    unit = np.eye(3, dtype=int)
    corner_shifts = np.array([
        [(0, 0, 0), tuple(unit[a]),
         tuple(unit[a] + unit[b]), (1, 1, 1)]
        for a, b, _ in permutations(range(3))
    ])
    centers = [(axis[1:] + axis[:-1]) / 2 for axis in axes]
    for index in product(*(range(n - 1) for n in shape)):
        x, y, z = (axis[i] for axis, i in zip(centers, index, strict=True))
        if (y < bore and z < bore) or (slotted and near < x < far and y < 5.):
            continue
        indices = np.ravel_multi_index(tuple(np.moveaxis(corner_shifts + index, -1, 0)), shape)
        cells.extend(indices)
    active, remapped = np.unique(cells, return_inverse=True)
    return nodes[active], remapped.reshape(-1, 4)


def elastic_matrix(layer_axis=None, layer_ratio=1.):
    shear = MODULUS_MPA / (2 * (1 + POISSON))
    lame = MODULUS_MPA * POISSON / ((1 + POISSON) * (1 - 2 * POISSON))
    stiffness = np.eye(6) * shear
    stiffness[:3, :3] = 2 * shear * np.eye(3) + lame
    if layer_axis is None or layer_ratio == 1.:
        return stiffness
    # In-plane moduli stay fixed. The through-layer normal and the two
    # shears across layers share the stiffness multiplier. Scale compliance
    # by congruence to keep reciprocity and positive strain energy.
    scale = np.ones(6)
    normal = "xyz".index(layer_axis)
    softened = [normal, *(3 + i for i, shear_axes in enumerate(("xy", "yz", "xz"))
                          if layer_axis in shear_axes)]
    scale[softened] = 1 / sqrt(layer_ratio)
    return np.linalg.inv(np.linalg.inv(stiffness) * np.outer(scale, scale))


def element_terms(vertices):
    coords = np.concatenate((np.ones((*vertices.shape[:2], 1)), vertices), axis=2)
    volume = np.abs(np.linalg.det(coords)) / 6
    dx, dy, dz = np.moveaxis(np.linalg.inv(coords)[:, 1:, :], 1, 0)
    strain = np.zeros((len(vertices), 6, 12))
    strain[:, 0, 0::3] = dx
    strain[:, 1, 1::3] = dy
    strain[:, 2, 2::3] = dz
    strain[:, 3, 0::3], strain[:, 3, 1::3] = dy, dx
    strain[:, 4, 1::3], strain[:, 4, 2::3] = dz, dy
    strain[:, 5, 0::3], strain[:, 5, 2::3] = dz, dx
    return volume, strain


def solve(length, outer, size, slotted, *, layer_axis=None, layer_ratio=1.):
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import spsolve

    nodes, tets = mesh_octant(length, outer, size, slotted)
    vertices = nodes[tets]
    volumes, strain = element_terms(vertices)
    material = elastic_matrix(layer_axis, layer_ratio)
    elements = np.einsum("esi,st,etj,e->eij", strain, material, strain, volumes, optimize=True)
    count = nodes.size
    dofs = (3 * tets[..., None] + np.arange(3)).reshape(-1, 12)
    indices = np.broadcast_arrays(dofs[:, :, None], dofs[:, None, :])
    matrix = coo_matrix((elements.ravel(), tuple(index.ravel() for index in indices)),
                        shape=(count, count)).tocsr()
    constrained = (nodes == 0.).ravel()
    free = ~constrained
    force = np.zeros(count)
    # Some cells have fewer than three end vertices. Select true exterior triangles.
    on_end = vertices[:, :, 0] == length / 2
    selected = np.count_nonzero(on_end, axis=1) == 3
    faces = tets[selected][on_end[selected]].reshape(-1, 3)
    edge_a = nodes[faces[:, 1]] - nodes[faces[:, 0]]
    edge_b = nodes[faces[:, 2]] - nodes[faces[:, 0]]
    area = np.linalg.norm(np.cross(edge_a, edge_b), axis=1) / 2
    np.add.at(force, 3 * faces.ravel(), np.repeat(area * TRACTION_MPA / 3, 3))
    displacement = np.zeros(count)
    displacement[free] = spsolve(matrix[free][:, free], force[free])
    reaction = matrix @ displacement - force
    stress = np.einsum("st,etj,ej->es", material, strain, displacement[dofs], optimize=True)
    centroids = vertices.mean(axis=1)
    x, y, z = centroids.T
    axial_peak = np.argmax(stress[:, 0])
    band = ((x > length / 2 - 23.) & (x < length / 2 - 13.)
            & (y > 5.5) & (y < 7.) & (z > outer / 2 - 5.))
    return {
        "max_mesh_step_mm": size, "nodes_octant": len(nodes), "tetrahedra_octant": len(tets),
        "volume_full_mm3": 8 * sum(volumes),
        "traction_force_at_one_end_n": 4 * sum(force[0::3]),
        "axial_reaction_at_middle_n": 4 * sum(reaction[0::3][constrained[0::3]]),
        "max_free_residual_n": max(abs(reaction[free])),
        "mean_axial_end_displacement_mm": np.average(displacement[3 * faces].mean(axis=1), weights=area),
        "probe_volume_octant_mm3": sum(volumes[band]),
        "probe_mean_axial_stress_mpa": np.average(stress[band, 0], weights=volumes[band]),
        "max_sampled_axial_stress_mpa": stress[axial_peak, 0],
        "max_sampled_axial_location_mm": centroids[axial_peak].tolist(),
    }


def check_geometry(step_path):
    cq = cad_backend()
    solids = cq.importers.importStep(str(step_path)).solids().vals()
    if len(solids) != 1 or not solids[0].isValid():
        raise ValueError("È richiesto un singolo manicotto STEP valido.")
    solid = solids[0]
    bounds = solid.BoundingBox()
    length, outer = bounds.xlen, bounds.ylen
    if length <= 46. or outer <= 24. or abs(outer - bounds.zlen) > 1.e-7:
        raise ValueError("Dimensioni del manicotto incompatibili con il modello.")
    centered = solid.translate(-bounds.center)
    rebuilt = box(cq, length, outer, outer).cut(box(cq, length + 2, outer - 10, outer - 10))
    for x in (-length / 2 + 18., length / 2 - 18.):
        rebuilt = rebuilt.cut(box(cq, 10., 10., outer+2., (x, 0., 0.)))
    model = rebuilt.val()
    difference = centered.cut(model).Volume() + model.cut(centered).Volume()
    if abs(difference) > 1.e-5:
        raise ValueError(f"Il modello nominale differisce dallo STEP di {difference:g} mm³.")
    return length, outer, solid.Volume()


def main():
    import scipy

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--step", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--layer-sensitivity", action="store_true",
                        help="Confronta tre normali agli strati in due scenari ipotetici.")
    args = parser.parse_args()
    if args.step.resolve() == args.out.resolve():
        parser.error("Scegli un file di uscita separato dallo STEP.")
    length, outer, volume = check_geometry(args.step)
    report = {
        "step_file": args.step.name, "step_sha256": sha256(args.step.read_bytes()).hexdigest(),
        "length_mm": length, "outside_square_mm": outer, "step_volume_mm3": volume,
        "numpy_version": np.__version__, "scipy_version": scipy.__version__,
        "elastic_modulus_scenario_mpa": MODULUS_MPA, "poisson_ratio_scenario": POISSON,
        "axial_end_traction_mpa": TRACTION_MPA,
        "scope": "Linear isotropic elastic sleeve. Octant symmetry, uniform end traction, empty slots.",
        "probe": "Upper wall, Y from 5.5 to 7 mm from the slot centre, along the 10 mm length of the slot.",
        "exclusions": "Pin bearing, print anisotropy, creep, dynamic excitation and sharp-corner strength.",
    }
    if args.layer_sensitivity:
        report.update(
            scope="Linear elastic sleeve with aligned isotropic and orthotropic scenarios and identical axial traction.",
            exclusions="Measured print properties, pin bearing, interlayer failure, creep, dynamic excitation.",
            layer_ratio_definition="E normal to layers and shear moduli across layers over isotropic references.",
            scenarios=[
                {"layer_normal": axis, "layer_stiffness_ratio": ratio,
                 "slotted_meshes": [solve(length, outer, size, True, layer_axis=axis, layer_ratio=ratio)
                                     for size in (2., 1.35)]}
                for axis, ratio in ((None, 1.), *product("xyz", (.75, .5)))
            ],
        )
    else:
        report.update(intact_control=solve(length, outer, 3., False),
                      slotted_meshes=[solve(length, outer, size, True) for size in (3., 2., 1.35, 1.)])
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
