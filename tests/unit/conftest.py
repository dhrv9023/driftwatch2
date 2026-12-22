import sys
from pathlib import Path

# Lets the test modules import their helper module by name (pytest uses importlib mode).
sys.path.insert(0, str(Path(__file__).parent))
