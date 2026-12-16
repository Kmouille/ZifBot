# ZifBot

Un bot Discord (système de tickets) accompagné d'un panneau de contrôle de bureau.

## Installation

Il faut [uv](https://docs.astral.sh/uv/) et Python 3.12 ou plus récent.

```sh
uv sync
```

## Lancer le panneau

```sh
uv run python starts.py
```

## Développement

```sh
uv run ruff check .          # lint
uv run ruff format .         # mise en forme
uv run pyright               # vérification des types
uv run pytest                # tests
uv run pre-commit install    # ruff et gitleaks avant chaque commit
```

Ne jamais committer de token Discord : `config.json`, `.env` et `auth.json` sont ignorés par git.
