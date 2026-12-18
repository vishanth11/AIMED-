"""Isolated Julia/PySR subprocess; no test truth is passed."""
import sys, json
import numpy as np
from .extract import pysr_extract
from .config import save_json

if __name__=='__main__':
    cfg=json.loads(sys.argv[1])
    with np.load(sys.argv[2]) as d:
        expr,info=pysr_extract(cfg,d['x'],d['y'])
    save_json(sys.argv[3],info)
