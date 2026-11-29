"""Screening lineare di una trave. Le molle torsionali sono ipotesi, in N mm/rad."""
import numpy as np


def midpoint_deflection(length, ei, load, elements, relative_spring=None, uniform_load=0.):
    if elements % 6 or elements < 6:
        raise ValueError("Suddividere con un multiplo di sei elementi.")
    x = length/elements
    joints = {elements//3:2*(elements+1), 2*elements//3:2*(elements+1)+1} if relative_spring is not None else {}
    dof = 2*(elements+1)+len(joints)
    matrix = np.zeros((dof,dof))
    cell = (ei/x**3)*np.array([[12,6*x,-12,6*x],[6*x,4*x*x,-6*x,2*x*x],
                              [-12,-6*x,12,-6*x],[6*x,2*x*x,-6*x,4*x*x]])
    force = np.zeros(dof)
    consistent = uniform_load*x*np.array([.5,x/12,.5,-x/12])
    for node in range(elements):
        indices = [2*node,joints.get(node,2*node+1),2*node+2,2*node+3]
        matrix[np.ix_(indices,indices)] += cell
        force[indices] += consistent
    for node, second_rotation in joints.items():
        indices = [2*node+1,second_rotation]
        matrix[np.ix_(indices,indices)] += relative_spring*ei/length*np.array([[1,-1],[-1,1]])
    free = [i for i in range(dof) if i not in (0,2*elements)]
    force[elements] += load
    displacement = np.linalg.solve(matrix[np.ix_(free,free)],force[free])
    return float(displacement[free.index(elements)])


def beam_screen(length, inertia, load):
    ei = 1000.*inertia
    analytic = load*length**3/(48*ei)
    return {"modulus_mpa_assumed":1000., "supports":"simple", "only_load":"static arm mass, midpoint",
            "ideal_analytic_mm":analytic,
            "cases":[{"spring_relative_to_ei_over_l":factor,
                      "elements":[6,12,24],
                      "midspan_mm":[midpoint_deflection(length,ei,load,n,factor) for n in (6,12,24)]}
                     for factor in (None,10.,1.,.1)]}
