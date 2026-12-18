from pathlib import Path
import yaml, numpy as np, json

def load_config(path):
    cfg = yaml.safe_load(Path(path).read_text())
    assert cfg['grid'] >= 3 and cfg['steps'] >= 2
    assert cfg['case'] in ('temperature_mobility','stress_mobility','thermal_conductivity','switching')
    assert 1 <= cfg['sensor_count'] <= cfg['grid']**2
    assert cfg['end_time'] > 0 and all(0 <= n < 1 for n in cfg['noise_levels'])
    assert all(v > 0 for v in cfg['conditions']['bias']+cfg['conditions']['power'])
    assert all(v > -1 for v in cfg['conditions']['ambient'])
    assert all(0 < v <= 1 for v in cfg['conditions']['pulse'])
    return cfg

def save_json(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, indent=2, default=lambda x: x.tolist() if isinstance(x,np.ndarray) else float(x)))
