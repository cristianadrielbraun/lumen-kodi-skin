"""The skin's PNGs that media/Textures.xbt already holds (make_textures.py packs them): Kodi reads those from the
bundle, so the installable zip (build_repo.py) and a deploy (deploy.sh) leave the files out.

    python3 tools/packed.py     # one path per line, relative to skin.lumen/ (media/lumen/pill.png ...)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xbt  # noqa: E402

SKIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'skin.lumen')


def packed_files():
	"""{path relative to skin.lumen/} of every file under media/ whose name Textures.xbt holds."""
	_, names = xbt.entries(os.path.join(SKIN, 'media', 'Textures.xbt'))
	names = {n.lower() for n in names}
	out = set()
	for folder, _, files in os.walk(os.path.join(SKIN, 'media')):
		for name in files:
			rel = os.path.relpath(os.path.join(folder, name), os.path.join(SKIN, 'media')).replace(os.sep, '/')
			if rel.lower() in names:
				out.add('media/' + rel)
	return out


if __name__ == '__main__':
	print('\n'.join(sorted(packed_files())))
