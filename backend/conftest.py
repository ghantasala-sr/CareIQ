import os
import sys

# Ensure the backend package root is importable as `agent.*`, `services.*`, etc.
sys.path.insert(0, os.path.dirname(__file__))
