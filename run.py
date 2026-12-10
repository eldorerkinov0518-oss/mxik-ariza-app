"""Entry point for the packaged program (PyInstaller needs a plain script)."""

import sys

from mxik_ariza.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
