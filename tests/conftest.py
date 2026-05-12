import sys
from pathlib import Path

PIPELINE_DIR = Path(__file__).parents[1]
sys.path.insert(0, str(PIPELINE_DIR))
sys.path.insert(0, str(PIPELINE_DIR / "modules"))
