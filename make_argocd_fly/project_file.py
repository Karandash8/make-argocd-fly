import logging
import os

import yaml

from make_argocd_fly import default
from make_argocd_fly.exception import ConfigFileError


log = logging.getLogger(__name__)

PROJECT_FILE_NAMES = ('make-argocd-fly.yaml', 'make-argocd-fly.yml', 'maf.yaml', 'maf.yml')
STRING_SETTINGS = ('config_dir', 'source_dir', 'output_dir', 'cache_dir', 'tmp_dir', 'var_identifier')
LIST_SETTINGS = ('experimental',)
PROJECT_SETTINGS = STRING_SETTINGS + LIST_SETTINGS
BUILTIN_DEFAULTS = {
  'config_dir': default.CONFIG_DIR,
  'source_dir': default.SOURCE_DIR,
  'output_dir': default.OUTPUT_DIR,
  'cache_dir': default.CACHE_DIR,
  'tmp_dir': default.TMP_DIR,
  'var_identifier': default.VAR_IDENTIFIER,
  'experimental': None,
}


def find_project_file(root_dir: str) -> str | None:
  found = [os.path.join(root_dir, name) for name in PROJECT_FILE_NAMES if os.path.isfile(os.path.join(root_dir, name))]

  if len(found) > 1:
    raise ConfigFileError(f'Multiple project files found in `{root_dir}`: {", ".join(os.path.basename(p) for p in found)}; keep only one')

  return found[0] if found else None


def _validate(settings: object, path: str) -> dict:
  if settings is None:
    return {}

  if not isinstance(settings, dict):
    raise ConfigFileError(f'Project file `{path}` must contain a mapping')

  unknown = sorted(str(key) for key in settings if key not in PROJECT_SETTINGS)
  if unknown:
    raise ConfigFileError(f'Unknown key(s) in project file `{path}`: {", ".join(unknown)}')

  for key in STRING_SETTINGS:
    if key in settings and (not isinstance(settings[key], str) or not settings[key]):
      raise ConfigFileError(f'Key `{key}` in project file `{path}` must be a non-empty string')

  for key in LIST_SETTINGS:
    if key in settings and (not isinstance(settings[key], list) or not all(isinstance(item, str) for item in settings[key])):
      raise ConfigFileError(f'Key `{key}` in project file `{path}` must be a list of strings')

  return settings


def load_project_file(root_dir: str) -> dict:
  path = find_project_file(root_dir)
  if path is None:
    return {}

  log.info(f'Using project file `{path}`')
  try:
    with open(path) as f:
      settings = yaml.safe_load(f)
  except yaml.YAMLError as e:
    raise ConfigFileError(f'Invalid YAML in project file `{path}`: {e}') from e

  return _validate(settings, path)


def apply_project_file(kwargs: dict) -> dict:
  '''Fill project settings not given on the CLI (None or absent) from the project file.

  Precedence: CLI flag > project file > built-in default.
  '''
  settings = load_project_file(kwargs.get('root_dir') or default.ROOT_DIR)
  merged = dict(kwargs)

  for key in PROJECT_SETTINGS:
    if merged.get(key) is None:
      merged[key] = settings.get(key, BUILTIN_DEFAULTS[key])

  return merged
