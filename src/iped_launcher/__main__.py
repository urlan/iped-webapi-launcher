"""Allow `python -m iped_launcher`."""
import sys

from .app import main

sys.exit(main())
