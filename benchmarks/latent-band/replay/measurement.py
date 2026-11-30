import json
import math
import sys
from pathlib import Path

from p4_replay import run_seed


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit('Usage: python measurement.py REQUEST.json RESPONSE.json')

    request_path = Path(sys.argv[1])
    response_path = Path(sys.argv[2])
    request = json.loads(request_path.read_text(encoding='utf-8'))
    if not isinstance(request, dict):
        raise ValueError('The request must be a JSON object')

    schema_version = request.get('schema_version')
    if type(schema_version) is not int or schema_version != 1:
        raise ValueError('schema_version must be the integer 1')
    if 'measurement_id' not in request:
        raise ValueError('measurement_id is required')
    measurement_id = request['measurement_id']

    inputs = request.get('inputs')
    if not isinstance(inputs, dict):
        raise ValueError('inputs must be a JSON object')
    seed = inputs.get('seed')
    if type(seed) is not int or not 260401 <= seed <= 260408:
        raise ValueError('inputs.seed must be an integer from 260401 through 260408')

    replay = run_seed(seed)
    if not isinstance(replay, dict):
        raise ValueError('run_seed must return a dictionary')
    observations = replay.get('observations')
    if not isinstance(observations, dict):
        raise ValueError('run_seed must return an observations object')
    for name, value in observations.items():
        if type(value) is int:
            continue
        if type(value) is not float or not math.isfinite(value):
            raise ValueError(f'Observation {name!r} must be a finite JSON number')

    if 'measurement_id' in replay:
        replay_id = json.dumps(replay['measurement_id'], allow_nan=False, sort_keys=True)
        request_id = json.dumps(measurement_id, allow_nan=False, sort_keys=True)
        if replay_id != request_id:
            raise ValueError('run_seed returned a conflicting measurement_id')

    response = {**replay, 'measurement_id': measurement_id}
    encoded = json.dumps(response, allow_nan=False)
    response_path.write_text(encoded + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
