import json
import math
import sys
from pathlib import Path


DISCOVERY_SEEDS = frozenset({1101, 1102, 1103, 1104, 1105, 1106})


def reject_constant(token: str) -> None:
    raise ValueError(f"Invalid JSON constant {token!r}")


def parse_finite_float(token: str) -> float:
    value = float(token)
    if not math.isfinite(value):
        raise ValueError(f"JSON number exceeds the finite float range: {token!r}")
    return value


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(f"Usage: {sys.argv[0]} REQUEST_JSON RESPONSE_JSON")

    request_path = Path(sys.argv[1])
    response_path = Path(sys.argv[2])
    with request_path.open(encoding="utf-8") as request_file:
        request = json.load(
            request_file,
            parse_constant=reject_constant,
            parse_float=parse_finite_float,
        )

    if not isinstance(request, dict):
        raise ValueError("The request must be a JSON object")
    version = request.get("schema_version")
    if type(version) is not int or version != 1:
        raise ValueError("schema_version must be the JSON integer 1")
    if "measurement_id" not in request:
        raise ValueError("The request must contain measurement_id")
    inputs = request.get("inputs")
    if not isinstance(inputs, dict):
        raise ValueError("inputs must be a JSON object")
    seed = inputs.get("seed")
    if type(seed) is not int or seed not in DISCOVERY_SEEDS:
        raise ValueError("inputs.seed must be a JSON integer from 1101 through 1106")

    from p4_benchmark import run_seed

    result = run_seed(seed)
    if not isinstance(result, dict):
        raise ValueError("run_seed must return a dictionary")
    observations = result.get("observations")
    if not isinstance(observations, dict):
        raise ValueError("run_seed must return an observations object")
    for name, value in observations.items():
        if not isinstance(name, str):
            raise ValueError("Observation names must be strings")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"Observation {name!r} must be numeric")
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError(f"Observation {name!r} must be finite")

    response = {**result, "measurement_id": request["measurement_id"]}
    serialized = json.dumps(response, allow_nan=False)
    response_path.write_text(serialized + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
