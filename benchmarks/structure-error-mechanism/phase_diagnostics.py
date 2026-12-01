"""Recover exact Synthetic D phase geometry and construct matched directional errors."""

import numpy as np

from transfer_models import PAIRS, SplitMix64, phase_map, property_values
from generate import fingerprints

DIRECTIONS = ("sensitive", "orthogonal")
RADIUS_CAP = 0.02


def structural_gradient(fractions, seed):
    stream = SplitMix64(seed)
    gradient = np.zeros_like(fractions)
    for phase in stream.phase_order()[:2]:
        peak,balance,height,width = (stream.uniform(low,high) for low,high in
                                     ((0.45,0.73),(0.24,0.76),(0.75,1.15),(0.10,0.20)))
        target = np.empty(3)
        target[phase] = peak
        target[[i for i in range(3) if i!=phase]] = [(1-peak)*balance,(1-peak)*(1-balance)]
        offset = fractions-target
        hill = height*np.exp(-np.sum(offset**2,axis=1)/(2*width**2))
        gradient -= hill[:,None]*offset/width**2
    beta = stream.uniform(0.22,0.42)
    for i,j in PAIRS:
        gradient[:,i] += 3*beta*fractions[:,j]
        gradient[:,j] += 3*beta*fractions[:,i]
    return gradient


def normalized_spectra(phases,basis):
    raw = phases@basis
    return raw/raw.sum(axis=1,keepdims=True)


def phase_errors(library, seeds):
    prop = int(seeds["property_seed"])
    fractions = phase_map(library.x,int(seeds["phase_seed"]))
    y,structure,_,_ = property_values(library.x,fractions,prop)
    basis = fingerprints(library.scan_axis)
    if (not np.allclose(y,library.y,atol=1e-11,rtol=0)
            or not np.allclose(normalized_spectra(fractions,basis),library.spectra,atol=1e-11,rtol=0)):
        raise ValueError("Known phase or property functions do not reproduce the Synthetic D archive.")
    gradient = structural_gradient(fractions,prop)
    gradient -= gradient.mean(axis=1,keepdims=True)
    strength = np.linalg.norm(gradient,axis=1)
    sensitive = np.divide(gradient,strength[:,None],out=np.zeros_like(gradient),where=strength[:,None]>1e-10)
    orthogonal = np.cross(np.ones(3)/np.sqrt(3),sensitive)
    directions = {"sensitive":sensitive,"orthogonal":orthogonal}
    for unit in directions.values():
        eps = 1e-6
        positive = property_values(library.x,fractions+eps*unit,prop)[1]
        negative = property_values(library.x,fractions-eps*unit,prop)[1]
        exact = np.sum(gradient*unit,axis=1)
        if not np.allclose((positive-negative)/(2*eps),exact,atol=1e-7,rtol=1e-7):
            raise ValueError("Analytical structural gradient differs from finite differences.")
    largest = np.maximum(np.abs(sensitive),np.abs(orthogonal))
    limits = np.divide(fractions,largest,out=np.full_like(fractions,np.inf),where=largest>1e-12)
    radius = np.minimum(RADIUS_CAP,0.8*limits.min(axis=1))
    radius[(strength<=1e-10)|(radius<=1e-10)] = 0
    result = {}
    span = float(np.ptp(library.y))
    for key,unit in directions.items():
        for sign in (1,-1):
            changed = fractions+sign*radius[:,None]*unit
            if (np.any(changed<0) or not np.allclose(changed.sum(1),1,rtol=0,atol=1e-12)
                    or not np.allclose(np.linalg.norm(changed-fractions,axis=1),radius,rtol=0,atol=1e-12)):
                raise ValueError("Invalid or mismatched phase perturbation.")
            change = property_values(library.x,changed,prop)[1] - structure
            result[key,sign] = (normalized_spectra(changed,basis), 100*change/span)
    return result,radius
