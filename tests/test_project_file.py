import pytest

from make_argocd_fly import default
from make_argocd_fly.exception import ConfigFileError
from make_argocd_fly.experimental import ExperimentalFeature, parse_experimental
from make_argocd_fly.project_file import apply_project_file, find_project_file, load_project_file


def test_find_project_file__missing(tmp_path):
  assert find_project_file(str(tmp_path)) is None


@pytest.mark.parametrize('name', ['make-argocd-fly.yaml', 'make-argocd-fly.yml', 'maf.yaml', 'maf.yml'])
def test_find_project_file__any_supported_name(tmp_path, name):
  (tmp_path / name).write_text('{}')

  assert find_project_file(str(tmp_path)) == str(tmp_path / name)


@pytest.mark.parametrize('names', [
  ('make-argocd-fly.yaml', 'make-argocd-fly.yml'),
  ('maf.yaml', 'maf.yml'),
  ('make-argocd-fly.yaml', 'maf.yaml'),
  ('make-argocd-fly.yml', 'maf.yml'),
])
def test_find_project_file__multiple_files_error(tmp_path, names):
  for name in names:
    (tmp_path / name).write_text('{}')

  with pytest.raises(ConfigFileError, match='Multiple project files'):
    find_project_file(str(tmp_path))


def test_load_project_file__missing_returns_empty(tmp_path):
  assert load_project_file(str(tmp_path)) == {}


def test_load_project_file__empty_returns_empty(tmp_path):
  (tmp_path / 'make-argocd-fly.yaml').write_text('')

  assert load_project_file(str(tmp_path)) == {}


def test_load_project_file__short_name(tmp_path):
  (tmp_path / 'maf.yml').write_text('config_dir: c\n')

  assert load_project_file(str(tmp_path)) == {'config_dir': 'c'}


def test_load_project_file__all_keys(tmp_path):
  (tmp_path / 'make-argocd-fly.yaml').write_text(
    'config_dir: c\nsource_dir: s\noutput_dir: o\ncache_dir: ca\ntmp_dir: t\nvar_identifier: "%"\nexperimental: [incremental-output]\n'
  )

  assert load_project_file(str(tmp_path)) == {
    'config_dir': 'c',
    'source_dir': 's',
    'output_dir': 'o',
    'cache_dir': 'ca',
    'tmp_dir': 't',
    'var_identifier': '%',
    'experimental': ['incremental-output'],
  }


@pytest.mark.parametrize('content, match', [
  ('- a\n', 'must contain a mapping'),
  ('unknown_key: 1\n', 'Unknown key'),
  ('root_dir: x\n', 'Unknown key'),
  ('render_envs: dev\n', 'Unknown key'),
  ('config_dir: 1\n', '`config_dir` .* non-empty string'),
  ('config_dir: ""\n', '`config_dir` .* non-empty string'),
  ('experimental: incremental-output\n', '`experimental` .* list of strings'),
  ('experimental: [1]\n', '`experimental` .* list of strings'),
  ('config_dir: [\n', 'Invalid YAML'),
])
def test_load_project_file__invalid(tmp_path, content, match):
  (tmp_path / 'make-argocd-fly.yaml').write_text(content)

  with pytest.raises(ConfigFileError, match=match):
    load_project_file(str(tmp_path))


def test_apply_project_file__no_file_uses_builtin_defaults(tmp_path):
  merged = apply_project_file({'root_dir': str(tmp_path), 'config_dir': None})

  assert merged['config_dir'] == default.CONFIG_DIR
  assert merged['source_dir'] == default.SOURCE_DIR
  assert merged['output_dir'] == default.OUTPUT_DIR
  assert merged['cache_dir'] == default.CACHE_DIR
  assert merged['tmp_dir'] == default.TMP_DIR
  assert merged['var_identifier'] == default.VAR_IDENTIFIER
  assert merged['experimental'] is None


def test_apply_project_file__file_overrides_default(tmp_path):
  (tmp_path / 'make-argocd-fly.yaml').write_text('config_dir: my-config\nexperimental: [incremental-output]\n')

  merged = apply_project_file({'root_dir': str(tmp_path), 'config_dir': None, 'experimental': None})

  assert merged['config_dir'] == 'my-config'
  assert merged['source_dir'] == default.SOURCE_DIR
  assert merged['experimental'] == ['incremental-output']


def test_apply_project_file__cli_overrides_file(tmp_path):
  (tmp_path / 'make-argocd-fly.yaml').write_text('config_dir: my-config\nexperimental: [incremental-output]\n')

  merged = apply_project_file({'root_dir': str(tmp_path), 'config_dir': 'cli-config', 'experimental': 'other'})

  assert merged['config_dir'] == 'cli-config'
  assert merged['experimental'] == 'other'


def test_apply_project_file__keeps_unrelated_kwargs(tmp_path):
  merged = apply_project_file({'root_dir': str(tmp_path), 'render_envs': 'dev', 'loglevel': 'DEBUG'})

  assert merged['render_envs'] == 'dev'
  assert merged['loglevel'] == 'DEBUG'


def test_parse_experimental__list():
  assert parse_experimental(['incremental-output', 'unknown']) == ({ExperimentalFeature.INCREMENTAL_OUTPUT}, ['unknown'])
