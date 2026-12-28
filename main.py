#!/usr/bin/env python3
import sys
from version import APP_VERSION

if __name__ == "__main__":
    if "--version" in sys.argv:
        print("MSI RGB Control %s" % APP_VERSION)
        sys.exit(0)
    from msi_rgb_gui import main
    sys.exit(main())
