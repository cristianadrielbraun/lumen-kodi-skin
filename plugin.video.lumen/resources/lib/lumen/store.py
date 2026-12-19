"""Tiny JSON-on-disk store. Writes are atomic so the plugin never reads a half-written file."""
import json
import os


def tmp_name(path):
	"""A temporary file beside path that no other write uses: plugin calls run at once in Kodi's one process (the movie
	page's rows), and a shared name let one call's os.replace take the file away from another's."""
	return '%s.%x.tmp' % (path, int.from_bytes(os.urandom(6), 'big'))


class Store:
	def __init__(self, base):
		self.base = base
		os.makedirs(os.path.join(base, 'widgets'), exist_ok=True)

	def _read(self, path, default=None):
		try:
			with open(path, encoding='utf-8') as f:
				return json.load(f)
		except (OSError, ValueError):
			return default

	def _write(self, path, data):
		tmp = tmp_name(path)
		with open(tmp, 'w', encoding='utf-8') as f:
			json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
		os.replace(tmp, path)

	def widget_path(self, key):
		return os.path.join(self.base, 'widgets', key + '.json')

	def read_widget(self, key):
		return self._read(self.widget_path(key))

	def write_widget(self, key, data):
		self._write(self.widget_path(key), data)

	def read_meta(self):
		return self._read(os.path.join(self.base, 'meta.json'), {})

	def write_meta(self, meta):
		self._write(os.path.join(self.base, 'meta.json'), meta)

	def read_checked(self):
		"""{widget key: when it was last fetched successfully}."""
		return self._read(os.path.join(self.base, 'checked.json'), {})

	def write_checked(self, checked):
		self._write(os.path.join(self.base, 'checked.json'), checked)
