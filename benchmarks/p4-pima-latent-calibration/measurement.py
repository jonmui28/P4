"""Invoke the established #17 Torch environment from the factory worker."""

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "runs/input"
CHECKPOINTS = (10, 20)


def fingerprint(forecast):
    return sha256(json.dumps(forecast, sort_keys=True, allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def main():
    python = Path.home() / "miniconda3/envs/Ag_NP_opt_env2_linux/bin/python"
    if not python.is_file():
        raise RuntimeError("The historical Locust PIMA Python environment is required.")
    library = str(python.parents[1] / "lib")
    threads = ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS", "NUMEXPR_NUM_THREADS")
    env = {**os.environ, **dict.fromkeys(threads, "1")}
    env["LD_LIBRARY_PATH"] = os.pathsep.join(filter(None, (library, env.get("LD_LIBRARY_PATH"))))
    subprocess.run([str(python), str(ROOT / "historical_worker.py"), *sys.argv[1:]],
                   cwd=ROOT, env=env, check=True)


if __name__ == "__main__":
    main()
