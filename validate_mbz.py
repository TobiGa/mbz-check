#!/usr/bin/env python3
"""Prüft eine Moodle-Kurssicherung (.mbz) auf Probleme in mebis. Aufruf: python3 validate_mbz.py kurs.mbz"""

import sys

from mbzcheck.cli import main

if __name__ == "__main__":
    sys.exit(main())
