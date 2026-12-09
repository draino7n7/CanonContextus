#!/usr/bin/env python3
"""CLI entry point for `python -m pipeline.citations`."""

from __future__ import annotations

import sys

from .parser import main

if __name__ == "__main__":
    sys.exit(main())
