"""conftest.py — makes the root package importable during local pytest runs."""
import sys
from pathlib import Path

# Add project root to sys.path so `import lakehouse` works without pip install
sys.path.insert(0, str(Path(__file__).parent))
