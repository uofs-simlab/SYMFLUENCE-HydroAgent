#!/Users/hivagheisari/Desktop/Hydro-Symf/SYMFLUENCE/examples/02_watershed_modelling/Symfenv/bin/python

import sys

from osgeo.gdal import deprecation_warn

# import osgeo_utils.ogrmerge as a convenience to use as a script
from osgeo_utils.ogrmerge import *  # noqa
from osgeo_utils.ogrmerge import main

deprecation_warn("ogrmerge")
sys.exit(main(sys.argv))
