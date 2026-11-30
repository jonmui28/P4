import numpy as np
from scipy.special import ndtr

def expected_improvement(mean, deviation, incumbent):
    out = mean - incumbent
    z = np.divide(out, deviation, out=np.zeros_like(out), where=deviation > 0)
    return np.where(deviation > 0, out * ndtr(z) + deviation * np.exp(-0.5*z**2)/np.sqrt(2*np.pi),
                    np.maximum(out, 0))

