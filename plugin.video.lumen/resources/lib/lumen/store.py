"""Tiny JSON-on-disk store. Writes are atomic so the plugin never reads a half-written file."""
import json
import os


def tmp_name(path):
	"""A temporary file beside path that no other write uses: the service's threads and plugin calls can write the same one at once
	(a movie page's rows), and a shared name let one's os.replace take the file away from another's."""
	return '%s.%x.tmp' % (path, int.from_bytes(os.urandom(6), 'big'))


def save(path, data, private=False):
	"""Write a file whole or not at all: data as JSON, or as it is when it is text or bytes. private: only Kodi's user can read it."""
	if not isinstance(data, (str, bytes)):
		data = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
	tmp = tmp_name(path)
	try:
		with open(tmp, 'wb', opener=(lambda name, flags: os.open(name, flags, 0o600)) if private else None) as f:
			f.write(data.encode('utf-8') if isinstance(data, str) else data)
		os.replace(tmp, path)
	except OSError:
		try:
			os.remove(tmp)
		except OSError:
			pass
		raise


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

	def widget_path(self, key):
		return os.path.join(self.base, 'widgets', key + '.json')

	def read_widget(self, key):
		return self._read(self.widget_path(key))

	def stamp(self, key):
		"""What tells one version of a row's file from another, without reading it (they are megabytes of JSON together);
		0 when there is none."""
		try:
			st = os.stat(self.widget_path(key))
			return [st.st_mtime_ns, st.st_size]
		except OSError:
			return 0

	def write_widget(self, key, data):
		save(self.widget_path(key), data)

	def drop_widget(self, key):
		try:
			os.remove(self.widget_path(key))
		except OSError:
			pass

	def meta(self, log=None):
		"""The titles' details kept on disk (metadb.py), a new view of them for each call."""
		from lumen.metadb import Meta
		return Meta(self.base, log)

	def read_checked(self):
		"""{widget key: when it was last fetched successfully}."""
		return self._read(os.path.join(self.base, 'checked.json'), {})

	def write_checked(self, checked):
		save(os.path.join(self.base, 'checked.json'), checked)
