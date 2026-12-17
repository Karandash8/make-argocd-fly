# CLI Reference

This section explains how to use the `make-argocd-fly` command-line interface (also available as the shortcut `maf`). You can always display the full help with:


```bash
make-argocd-fly -h
```

or equivalently:

```bash
maf -h
```

## 🔁 Input & Output Paths

| Flag               | Description                                              |
|--------------------|----------------------------------------------------------|
| `--root-dir`       | Root directory (default: current directory)              |
| `--config-dir`     | Directory containing config files (default: `config`)    |
| `--source-dir`     | Directory containing source files (default: `source`)    |
| `--output-dir`     | Directory for rendered output (default: `output`)        |
| `--cache-dir`      | Directory for cache files (default: `.cache`)            |
| `--tmp-dir`        | Directory for temporary files (default: `.tmp`)          |

Every flag above except `--root-dir`, plus `--var-identifier` and `--experimental`, can also be set in a [project file](configuration.md#-project-file) at `<root-dir>/make-argocd-fly.yaml` (or `maf.yaml`). Precedence: CLI flag > project file > built-in default.

---

## 🎯 Render Control

| Flag                   | Description                                                              |
|------------------------|--------------------------------------------------------------------------|
| `--render-envs`        | Comma-separated glob patterns for environments to render                 |
| `--render-apps`        | Comma-separated glob patterns for applications to render                 |
| `--skip-generate`      | Skip resource generation step                                            |
| `--preserve-tmp-dir`   | Keep temporary directory after execution                                 |

When `--render-envs` or `--render-apps` is used, `make-argocd-fly` performs a partial render. Applications that do not match the filters are copied from the existing output directory into the new output before the final swap. Examples: `--render-envs 'dev,prod'`, `--render-envs 'prod*'`, `--render-apps 'monitoring/*,frontend'`.

---

## 🔍 Debug & Inspection

| Flag                      | Description                                                                      |
|---------------------------|----------------------------------------------------------------------------------|
| `--dump-context`          | Dump per-stage context snapshots for debugging                                   |
| `--stats`                 | Print execution time statistics per stage and per application                   |
| `--var-identifier`        | Prefix used for variable interpolation in config files (default: `$`)           |
| `--loglevel`              | Logging level: `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL`               |
| `--skip-latest-version-check` | Suppress remote version check                                                |
| `--experimental`          | Comma-separated experimental features to enable                                |

`--dump-context` also preserves `.tmp` and writes JSON snapshots under `.tmp/context-dumps/<env>/<app>/`.

---

## 🔎 Linting & Validation

| Flag             | Description                                                                 |
|------------------|-----------------------------------------------------------------------------|
| `--yaml-linter`  | Run [`yamllint`](https://github.com/adrienverge/yamllint) on the output     |
| `--kube-linter`  | Run [`kube-linter`](https://github.com/stackrox/kube-linter) on the output  |

---

## 📦 Misc

| Flag            | Description                     |
|-----------------|---------------------------------|
| `-h`, `--help`  | Show CLI help                   |
| `--version`     | Show current version and exit   |
| `--max-concurrent-apps` | Max number of apps to render concurrently (default: 8) |
| `--max-subproc` | Max number of subprocesses to run concurrently (default: number of CPU cores) |
| `--max-io`      | Max number of I/O operations to run concurrently (default: 32) |

## Deprecated Flags

| Flag                  | Replacement / status                                              |
|-----------------------|-------------------------------------------------------------------|
| `--print-vars`        | Deprecated. Use `--dump-context` instead.                         |
| `--remove-output-dir` | Deprecated. Full renders already regenerate the output directory. |
