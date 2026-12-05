import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'resources', 'lib'))

from lumen import plugin  # noqa: E402

plugin.run(sys.argv)
