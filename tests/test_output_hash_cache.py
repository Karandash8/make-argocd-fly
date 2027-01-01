import hashlib
import io
import json
import logging

from make_argocd_fly.output_hash_cache import (
  CACHE_FILENAME,
  HASH_FILE_CHUNK_SIZE,
  HashCacheEntry,
  OutputHashCache,
  get_output_hash_cache_path,
  get_valid_cached_hash,
  load_output_hash_cache,
  save_output_hash_cache,
  sha256_bytes,
  sha256_file,
  with_cached_hashes,
  without_cached_paths,
)
from make_argocd_fly.output_inventory import FileRecord


def _write_cache(cache_dir, payload):
  cache_dir.mkdir(parents=True, exist_ok=True)
  (cache_dir / CACHE_FILENAME).write_text(json.dumps(payload), encoding='utf-8')


def _record(rel_path='dev/app/deployment.yaml', size=123, mtime_ns=456):
  return FileRecord(
    rel_path=rel_path,
    abs_path=f'/output/{rel_path}',
    size=size,
    mtime_ns=mtime_ns,
  )


def test_get_output_hash_cache_path__returns_cache_file_path(tmp_path):
  assert get_output_hash_cache_path(str(tmp_path / 'cache')) == str(tmp_path / 'cache' / CACHE_FILENAME)


def test_load_output_hash_cache__missing_cache_directory_loads_empty_cache(tmp_path):
  cache = load_output_hash_cache(str(tmp_path / 'missing-cache'))

  assert isinstance(cache, OutputHashCache)
  assert cache.entries == {}


def test_load_output_hash_cache__missing_cache_file_loads_empty_cache(tmp_path):
  cache_dir = tmp_path / 'cache'
  cache_dir.mkdir()

  cache = load_output_hash_cache(str(cache_dir))

  assert cache.entries == {}


def test_load_output_hash_cache__invalid_json_loads_empty_cache_and_logs_warning(tmp_path, caplog):
  cache_dir = tmp_path / 'cache'
  cache_dir.mkdir()
  (cache_dir / CACHE_FILENAME).write_text('{invalid json', encoding='utf-8')

  caplog.set_level(logging.WARNING)
  cache = load_output_hash_cache(str(cache_dir))

  assert cache.entries == {}
  assert 'Failed to load output hash cache' in caplog.text


def test_load_output_hash_cache__valid_json_loads_entries(tmp_path):
  cache_dir = tmp_path / 'cache'
  _write_cache(cache_dir, {
    'version': 1,
    'files': {
      'dev/app/deployment.yaml': {
        'size': 123,
        'mtime_ns': 456,
        'sha256': 'abc123',
      }
    }
  })

  cache = load_output_hash_cache(str(cache_dir))

  assert cache.entries == {
    'dev/app/deployment.yaml': HashCacheEntry(size=123, mtime_ns=456, sha256='abc123')
  }


def test_load_output_hash_cache__unknown_top_level_fields_are_ignored(tmp_path):
  cache_dir = tmp_path / 'cache'
  _write_cache(cache_dir, {
    'version': 1,
    'ignored': {'anything': True},
    'files': {
      'dev/app/deployment.yaml': {
        'size': 123,
        'mtime_ns': 456,
        'sha256': 'abc123',
      }
    }
  })

  cache = load_output_hash_cache(str(cache_dir))

  assert cache.entries == {
    'dev/app/deployment.yaml': HashCacheEntry(size=123, mtime_ns=456, sha256='abc123')
  }


def test_load_output_hash_cache__unknown_per_entry_fields_are_ignored(tmp_path):
  cache_dir = tmp_path / 'cache'
  _write_cache(cache_dir, {
    'version': 1,
    'files': {
      'dev/app/deployment.yaml': {
        'size': 123,
        'mtime_ns': 456,
        'sha256': 'abc123',
        'ignored': 'value',
      }
    }
  })

  cache = load_output_hash_cache(str(cache_dir))

  assert cache.entries == {
    'dev/app/deployment.yaml': HashCacheEntry(size=123, mtime_ns=456, sha256='abc123')
  }


def test_load_output_hash_cache__invalid_entries_are_skipped(tmp_path):
  cache_dir = tmp_path / 'cache'
  _write_cache(cache_dir, {
    'version': 1,
    'files': {
      'valid.yaml': {
        'size': 123,
        'mtime_ns': 456,
        'sha256': 'abc123',
      },
      'invalid-size.yaml': {
        'size': '123',
        'mtime_ns': 456,
        'sha256': 'abc123',
      },
      'invalid-mtime.yaml': {
        'size': 123,
        'mtime_ns': True,
        'sha256': 'abc123',
      },
      'invalid-sha.yaml': {
        'size': 123,
        'mtime_ns': 456,
        'sha256': None,
      },
      '/absolute.yaml': {
        'size': 123,
        'mtime_ns': 456,
        'sha256': 'abc123',
      },
      'invalid-structure.yaml': 'not a dict',
    }
  })

  cache = load_output_hash_cache(str(cache_dir))

  assert cache.entries == {
    'valid.yaml': HashCacheEntry(size=123, mtime_ns=456, sha256='abc123')
  }


def test_load_output_hash_cache__invalid_structure_loads_empty_cache_and_logs_warning(tmp_path, caplog):
  cache_dir = tmp_path / 'cache'
  _write_cache(cache_dir, {'version': 1, 'files': []})

  caplog.set_level(logging.WARNING)
  cache = load_output_hash_cache(str(cache_dir))

  assert cache.entries == {}
  assert 'Ignoring invalid output hash cache structure' in caplog.text


def test_save_output_hash_cache__creates_cache_dir(tmp_path):
  cache_dir = tmp_path / 'cache'
  cache = OutputHashCache(entries={
    'dev/app/deployment.yaml': HashCacheEntry(size=123, mtime_ns=456, sha256='abc123')
  })

  save_output_hash_cache(str(cache_dir), cache)

  assert (cache_dir / CACHE_FILENAME).is_file()


def test_save_and_load_output_hash_cache__round_trips_entries(tmp_path):
  cache_dir = tmp_path / 'cache'
  cache = OutputHashCache(entries={
    'dev/app/deployment.yaml': HashCacheEntry(size=123, mtime_ns=456, sha256='abc123'),
    'prod/app/service.yaml': HashCacheEntry(size=789, mtime_ns=101112, sha256='def456'),
  })

  save_output_hash_cache(str(cache_dir), cache)
  loaded_cache = load_output_hash_cache(str(cache_dir))

  assert loaded_cache == cache


def test_save_output_hash_cache__writes_deterministic_sorted_json(tmp_path):
  cache_dir = tmp_path / 'cache'
  cache = OutputHashCache(entries={
    'z.yaml': HashCacheEntry(size=3, mtime_ns=4, sha256='z'),
    'a.yaml': HashCacheEntry(size=1, mtime_ns=2, sha256='a'),
  })

  save_output_hash_cache(str(cache_dir), cache)

  assert (cache_dir / CACHE_FILENAME).read_text(encoding='utf-8') == '''{\n  "files": {\n    "a.yaml": {\n      "mtime_ns": 2,\n      "sha256": "a",\n      "size": 1\n    },\n    "z.yaml": {\n      "mtime_ns": 4,\n      "sha256": "z",\n      "size": 3\n    }\n  },\n  "version": 1\n}\n'''


def test_save_output_hash_cache__does_not_store_absolute_paths(tmp_path):
  cache_dir = tmp_path / 'cache'
  cache = OutputHashCache(entries={
    '/absolute.yaml': HashCacheEntry(size=1, mtime_ns=2, sha256='a'),
    'relative.yaml': HashCacheEntry(size=3, mtime_ns=4, sha256='b'),
  })

  save_output_hash_cache(str(cache_dir), cache)

  payload = json.loads((cache_dir / CACHE_FILENAME).read_text(encoding='utf-8'))

  assert payload['files'] == {
    'relative.yaml': {
      'size': 3,
      'mtime_ns': 4,
      'sha256': 'b',
    }
  }


def test_sha256_bytes__returns_expected_sha256():
  assert sha256_bytes(b'hello') == hashlib.sha256(b'hello').hexdigest()


def test_sha256_file__hashes_file_content_correctly(tmp_path):
  path = tmp_path / 'file.txt'
  path.write_bytes(b'hello file')

  assert sha256_file(str(path)) == hashlib.sha256(b'hello file').hexdigest()


def test_sha256_file__reads_in_chunks(mocker):
  class ChunkedBytesIO(io.BytesIO):
    read_sizes = []

    def __exit__(self, exc_type, exc_value, traceback):
      self.close()

    def read(self, size=-1):
      self.read_sizes.append(size)
      return super().read(size)

  file_obj = ChunkedBytesIO(b'a' * (HASH_FILE_CHUNK_SIZE + 1))
  mocker.patch('make_argocd_fly.output_hash_cache.open', return_value=file_obj)

  assert sha256_file('/output/file.yaml') == hashlib.sha256(b'a' * (HASH_FILE_CHUNK_SIZE + 1)).hexdigest()
  assert file_obj.read_sizes == [HASH_FILE_CHUNK_SIZE, HASH_FILE_CHUNK_SIZE, HASH_FILE_CHUNK_SIZE]


def test_get_valid_cached_hash__returns_hash_when_path_size_and_mtime_match():
  cache = OutputHashCache(entries={
    'dev/app/deployment.yaml': HashCacheEntry(size=123, mtime_ns=456, sha256='abc123')
  })

  assert get_valid_cached_hash(cache, _record()) == 'abc123'


def test_get_valid_cached_hash__returns_none_when_path_is_missing():
  cache = OutputHashCache(entries={
    'dev/app/deployment.yaml': HashCacheEntry(size=123, mtime_ns=456, sha256='abc123')
  })

  assert get_valid_cached_hash(cache, _record(rel_path='dev/app/service.yaml')) is None


def test_get_valid_cached_hash__returns_none_when_size_differs():
  cache = OutputHashCache(entries={
    'dev/app/deployment.yaml': HashCacheEntry(size=123, mtime_ns=456, sha256='abc123')
  })

  assert get_valid_cached_hash(cache, _record(size=124)) is None


def test_get_valid_cached_hash__returns_none_when_mtime_ns_differs():
  cache = OutputHashCache(entries={
    'dev/app/deployment.yaml': HashCacheEntry(size=123, mtime_ns=456, sha256='abc123')
  })

  assert get_valid_cached_hash(cache, _record(mtime_ns=457)) is None


def test_with_cached_hashes__adds_and_replaces_entries_without_mutating_original_cache():
  original = OutputHashCache(entries={
    'existing.yaml': HashCacheEntry(size=1, mtime_ns=2, sha256='old'),
    'unchanged.yaml': HashCacheEntry(size=3, mtime_ns=4, sha256='same'),
  })
  updates = {
    'existing.yaml': HashCacheEntry(size=5, mtime_ns=6, sha256='new'),
    'added.yaml': HashCacheEntry(size=7, mtime_ns=8, sha256='added'),
  }

  updated = with_cached_hashes(original, updates)

  assert updated.entries == {
    'existing.yaml': HashCacheEntry(size=5, mtime_ns=6, sha256='new'),
    'unchanged.yaml': HashCacheEntry(size=3, mtime_ns=4, sha256='same'),
    'added.yaml': HashCacheEntry(size=7, mtime_ns=8, sha256='added'),
  }
  assert original.entries == {
    'existing.yaml': HashCacheEntry(size=1, mtime_ns=2, sha256='old'),
    'unchanged.yaml': HashCacheEntry(size=3, mtime_ns=4, sha256='same'),
  }


def test_without_cached_paths__removes_entries_without_mutating_original_cache():
  original = OutputHashCache(entries={
    'remove.yaml': HashCacheEntry(size=1, mtime_ns=2, sha256='remove'),
    'keep.yaml': HashCacheEntry(size=3, mtime_ns=4, sha256='keep'),
  })

  updated = without_cached_paths(original, ['remove.yaml'])

  assert updated.entries == {
    'keep.yaml': HashCacheEntry(size=3, mtime_ns=4, sha256='keep'),
  }
  assert original.entries == {
    'remove.yaml': HashCacheEntry(size=1, mtime_ns=2, sha256='remove'),
    'keep.yaml': HashCacheEntry(size=3, mtime_ns=4, sha256='keep'),
  }


def test_without_cached_paths__ignores_missing_paths():
  original = OutputHashCache(entries={
    'keep.yaml': HashCacheEntry(size=3, mtime_ns=4, sha256='keep'),
  })

  updated = without_cached_paths(original, ['missing.yaml'])

  assert updated.entries == original.entries
  assert updated is not original
