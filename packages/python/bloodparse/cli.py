"""The command ``bloodparse``: the program itself."""

import os
import sys

from ._engine import PROGRAM


def main() -> None:
    os.execv(PROGRAM, ["bloodparse", *sys.argv[1:]])


if __name__ == "__main__":
    main()
