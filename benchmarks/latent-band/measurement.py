import json
import math
import sys
from pathlib import Path


def reject_json_constant(token: str) -> None:
    raise ValueError(f"Invalid JSON constant {token}")


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit("Usage: python measurement.py REQUEST_JSON RESPONSE_JSON")

    request_path = Path(sys.argv[1])
    response_path = Path(sys.argv[2])
    request = json.loads(
        request_path.read_text(encoding="utf-8"),
        parse_constant=reject_json_constant,
    )
    if not isinstance(request, dict):
        raise ValueError("Request must be a JSON object")

    schema_version = request.get("schema_version")
    if type(schema_version) is not int or schema_version != 1:
        raise ValueError("schema_version must be the JSON integer 1")
    if "measurement_id" not in request:
        raise ValueError("measurement_id is required")
    measurement_id = request["measurement_id"]

    inputs = request.get("inputs")
    if not isinstance(inputs, dict):
        raise ValueError("inputs must be a JSON object")
    seed = inputs.get("seed")
    if type(seed) is not int or not 260401 <= seed <= 260408:
        raise ValueError("inputs.seed must be a JSON integer from 260401 through 260408")

    from p4_latent_band import run_seed

    result = run_seed(seed)
    if not isinstance(result, dict):
        raise ValueError("run_seed must return a dictionary")
    observations = result.get("observations")
    if not isinstance(observations, dict):
        raise ValueError("run_seed must return an observations dictionary")
    for name, value in observations.items():
        if type(value) is int:
            continue
        if type(value) is not float or not math.isfinite(value):
            raise ValueError(f"Observation {name!r} must be a finite number")

    response = {**result, "measurement_id": measurement_id}
    payload = json.dumps(response, allow_nan=False)
    response_path.write_text(payload + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
