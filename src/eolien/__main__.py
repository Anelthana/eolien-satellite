"""``python -m eolien`` : même commande que ``eolien``."""
import sys

from .cli import main

sys.exit(main())
