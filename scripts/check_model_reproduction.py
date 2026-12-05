"""Compare a fixed-protocol rerun with the preserved experiment, without model selection."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import telemetry_failure_modeling as legacy


def check(run_id):
    original = ROOT / 'docs/model_improvement'
    repeated = ROOT / 'docs' / run_id
    read = lambda folder, name: json.loads((folder / name).read_text())
    first = read(original, 'evaluation.json')
    second = read(repeated, 'evaluation.json')
    # Timings, experiment paths and selection-file hashes are run-specific.
    keys = ['selected_name', 'baseline_saved_linux', 'baseline_fresh_local',
            'selected_challenger', 'validation_selected', 'validation_baseline',
            'operational_baseline', 'operational_selected', 'uncertainty',
            'thresholds_baseline', 'thresholds_selected', 'promotion',
            'independent_untouched_test']
    for key in keys:
        assert first[key] == second[key], key
    a = read(original, 'validation_candidates.json')
    b = read(repeated, 'validation_candidates.json')
    assert len(a) == len(b) == 10
    for x, y in zip(a, b):
        for key in ['name', 'feature_group', 'features', 'parameters', 'validation', 'validation_dates']:
            assert x[key] == y[key], (x['name'], key)
    assert read(original, 'feature_schema.json') == read(repeated, 'feature_schema.json')
    assert read(original, 'secondary_tasks.json') == read(repeated, 'secondary_tasks.json')
    differences = {}
    for name in ['baseline_predictions.parquet', 'validation_predictions.parquet', 'test_predictions.parquet']:
        a = pd.read_parquet(ROOT / 'artifacts/model_improvement_v1' / name)
        b = pd.read_parquet(ROOT / 'artifacts' / run_id / name)
        pd.testing.assert_frame_equal(a, b, check_exact=True)
        score_columns = [c for c in a if c.endswith('score')]
        differences[name] = max(float(np.max(np.abs(a[c] - b[c]))) for c in score_columns)
    for path, digest in read(repeated, 'artifact_manifest.json').items():
        assert legacy.sha256(ROOT / path) == digest, path
    result = {'status': 'PASS', 'repeat_run_id': run_id,
              'validation_candidates_retrained': 10,
              'exact_prediction_max_differences': differences,
              'feature_schema_and_enhanced_data_hash': 'PASS',
              'baseline_selected_secondary_and_operational_metrics': 'PASS',
              'meaning': 'Fixed-protocol reproducibility check; no new model search or independent holdout claim.'}
    legacy.dump(original / 'reproduction_verification.json', result)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id', default='model_reproduction_20261205')
    args = parser.parse_args()
    check(args.run_id)
