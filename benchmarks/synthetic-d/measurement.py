"""Factory entry point for one matched Synthetic D start block."""

import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from sd_study import STARTS, START_DESIGNS, evaluate_block, read_library


def main():
    request_path, response_path = map(Path, sys.argv[1:])
    request = json.loads(request_path.read_text(encoding="utf-8"))
    start = request["inputs"]["start"]
    if request["schema_version"] != 1 or type(start) is not int or start not in STARTS:
        raise ValueError("Invalid factory request for the Synthetic D benchmark.")
    with threadpool_limits(limits=1):
        starts = json.loads(START_DESIGNS.read_text(encoding="utf-8"))
        block = evaluate_block(read_library(), start, starts[str(start)])
    response = {"measurement_id": request["measurement_id"], **block}
    response_path.write_text(json.dumps(response, allow_nan=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
