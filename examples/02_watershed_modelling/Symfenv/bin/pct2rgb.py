#!/Users/hivagheisari/Desktop/Hydro-Symf/SYMFLUENCE/examples/02_watershed_modelling/Symfenv/bin/python

import sys

from osgeo.gdal import deprecation_warn

# import osgeo_utils.pct2rgb as a convenience to use as a script
from osgeo_utils.pct2rgb import *  # noqa
from osgeo_utils.pct2rgb import main

deprecation_warn("pct2rgb")
sys.exit(main(sys.argv))
