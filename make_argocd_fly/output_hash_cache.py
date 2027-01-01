import hashlib
import json
import logging
import os
from dataclasses import dataclass, field
from typing import Iterable, Any

from make_argocd_fly.output_inventory import FileRecord


log = logging.getLogger(__name__)

CACHE_FILENAME = 'output-hashes.json'
CACHE_VERSION = 1
HASH_FILE_CHUNK_SIZE = 1024 * 1024


@dataclass(frozen=True)
class HashCacheEntry:
  size: int
  mtime_ns: int
  sha256: str


@dataclass
class OutputHashCache:
  entries: dict[str, HashCacheEntry] = field(default_factory=dict)


def get_output_hash_cache_path(cache_dir: str) -> str:
  return os.path.join(cache_dir, CACHE_FILENAME)


def _is_valid_rel_path(rel_path: Any) -> bool:
  return isinstance(rel_path, str) and rel_path != '' and not os.path.isabs(rel_path)


def _load_entry(rel_path: str, raw_entry: Any) -> HashCacheEntry | None:
  if not _is_valid_rel_path(rel_path) or not isinstance(raw_entry, dict):
    return None

  size = raw_entry.get('size')
  mtime_ns = raw_entry.get('mtime_ns')
  sha256 = raw_entry.get('sha256')
  if isinstance(size, bool) or not isinstance(size, int):
    return None
  if isinstance(mtime_ns, bool) or not isinstance(mtime_ns, int):
    return None
  if not isinstance(sha256, str):
    return None

  return HashCacheEntry(size=size, mtime_ns=mtime_ns, sha256=sha256)


def load_output_hash_cache(cache_dir: str) -> OutputHashCache:
  cache_path = get_output_hash_cache_path(cache_dir)
  if not os.path.exists(cache_path):
    return OutputHashCache()

  try:
    with open(cache_path, encoding='utf-8') as f:
      raw_cache = json.load(f)
  except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
    log.warning(f'Failed to load output hash cache {cache_path}: {e!r}')
    return OutputHashCache()

  if not isinstance(raw_cache, dict) or raw_cache.get('version') != CACHE_VERSION or not isinstance(raw_cache.get('files'), dict):
    log.warning(f'Ignoring invalid output hash cache structure in {cache_path}')
    return OutputHashCache()

  entries: dict[str, HashCacheEntry] = {}
  for rel_path, raw_entry in raw_cache['files'].items():
    entry = _load_entry(rel_path, raw_entry)
    if entry is not None:
      entries[rel_path] = entry

  return OutputHashCache(entries=entries)


def save_output_hash_cache(cache_dir: str, cache: OutputHashCache) -> None:
  os.makedirs(cache_dir, exist_ok=True)
  cache_path = get_output_hash_cache_path(cache_dir)
  payload = {
    'version': CACHE_VERSION,
    'files': {
      rel_path: {
        'size': entry.size,
        'mtime_ns': entry.mtime_ns,
        'sha256': entry.sha256,
      }
      for rel_path, entry in cache.entries.items()
      if _is_valid_rel_path(rel_path)
    }
  }

  with open(cache_path, 'w', encoding='utf-8') as f:
    json.dump(payload, f, indent=2, sort_keys=True)
    f.write('\n')


def sha256_bytes(data: bytes) -> str:
  return hashlib.sha256(data).hexdigest()


def sha256_file(path: str) -> str:
  digest = hashlib.sha256()
  with open(path, 'rb') as f:
    for chunk in iter(lambda: f.read(HASH_FILE_CHUNK_SIZE), b''):
      digest.update(chunk)
  return digest.hexdigest()


def get_valid_cached_hash(cache: OutputHashCache, record: FileRecord) -> str | None:
  entry = cache.entries.get(record.rel_path)
  if entry is None or entry.size != record.size or entry.mtime_ns != record.mtime_ns:
    return None
  return entry.sha256


def with_cached_hashes(cache: OutputHashCache, updates: dict[str, HashCacheEntry]) -> OutputHashCache:
  return OutputHashCache(entries={**cache.entries, **updates})


def without_cached_paths(cache: OutputHashCache, rel_paths: Iterable[str]) -> OutputHashCache:
  entries = dict(cache.entries)
  for rel_path in rel_paths:
    entries.pop(rel_path, None)
  return OutputHashCache(entries=entries)
