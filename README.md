# ZifBot

Un bot Discord (système de tickets) accompagné d'un panneau de contrôle de bureau.

## Installation

Il faut [uv](https://docs.astral.sh/uv/) et Python 3.12 ou plus récent.

```sh
uv sync
```

## Lancer le panneau

```sh
uv run zifbot
```

Au premier lancement, le panneau demande de créer un mot de passe. Collez ensuite le token du bot dans
Configuration : il est rangé dans le trousseau du système (Gestionnaire d'identification Windows, Trousseau macOS,
Secret Service sous Linux), jamais dans un fichier.

## Lancer le bot seul, sur un serveur

```sh
DISCORD_TOKEN=... uv run zifbot-bot
```

Le token peut aussi venir d'un fichier `.env` dans le dossier courant (`DISCORD_TOKEN=...`). La variable
d'environnement est prioritaire sur le trousseau.

## Où sont les fichiers

| Fichier | Linux | Windows |
| --- | --- | --- |
| Réglages (`settings.json`), mot de passe (`auth.json`) | `~/.config/ZifBot` | `%APPDATA%\ZifBot` |
| Journal (`zifbot.log`, 3 fichiers de 1 Mo) | `~/.local/state/ZifBot/log` | `%APPDATA%\ZifBot\Logs` |

`ZIFBOT_HOME=<dossier>` regroupe tout dans un seul dossier (tests, installation portable).

Un ancien `scripts/Affichage/config.json` ou `scripts/bot/.env` est migré au premier lancement : le token part
dans le trousseau et l'ancien `config.json` est supprimé.

## Développement

```sh
uv run ruff check .          # lint
uv run ruff format .         # mise en forme
uv run pyright               # vérification des types
uv run pytest                # tests
uv run pre-commit install    # ruff et gitleaks avant chaque commit
```

Ne jamais committer de token Discord : `config.json`, `.env` et `auth.json` sont ignorés par git.
