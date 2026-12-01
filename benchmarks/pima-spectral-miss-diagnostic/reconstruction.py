import numpy as np


def restore_spectra(record, reference):
    encoded = np.asarray(record["coords"], dtype=np.float32)
    for index, layer in enumerate(record["layers"]):
        encoded = (encoded @ np.asarray(layer["weights"], dtype=np.float32).T
                   + np.asarray(layer["bias"], dtype=np.float32))
        if index < len(record["layers"]) - 1:
            encoded = np.tanh(encoded)
    square_root = encoded.astype(float) * np.asarray(record["scale"]) + np.asarray(record["center"])
    raw = np.maximum(square_root, 0)**2
    totals = raw.sum(axis=1, keepdims=True)
    predictions = np.divide(raw, totals, out=np.broadcast_to(reference, raw.shape).copy(), where=totals > 0)
    if not np.isfinite(predictions).all():
        raise ValueError("Non-finite inverse XRD transform.")
    return predictions, int(np.count_nonzero(totals == 0))


def decode(record, coords=None):
    encoded = np.asarray(record["coords"] if coords is None else coords, dtype=float)
    return encoded @ np.asarray(record["basis"]) + np.asarray(record["offset"])
