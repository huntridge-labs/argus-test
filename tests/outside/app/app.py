"""Planted bug for the test suite. Do not copy it."""

import subprocess
import sys

subprocess.call(sys.argv[1], shell=True)
