<!-- //// Neoffice — added file (no upstream equivalent): the branch/remote contract of -->
<!-- //// this fork and the commit-the-build pipeline, for whoever (human or agent) opens -->
<!-- //// the repo next. Upstream ships no CLAUDE.md; at the merge this file survives. -->

# Git Configuration

## Branch de production
- **Branche:** `version-16`
- **Remote:** `origin` (bvisible)

## Upstream (lecture seule)
- **Repo:** https://github.com/frappe/lms.git
- **Remote:** `upstream`
- **Ligne upstream:** les étiquettes `v16.x`, jamais `develop`
- **Usage:** Pull uniquement pour sync les mises à jour officielles

## Règles
1. TOUJOURS push sur `origin`, JAMAIS sur `upstream`
2. Pour sync: `git fetch upstream --tags`, puis la fusion d'une étiquette `v16.x` (voir `NEOFFICE_FORK_MARKERS.md`)
3. Branch de travail: `version-16`

## Build pipeline (commit-the-build)

⚠️ **Ne jamais lancer `yarn build` ou `bench build --app lms` localement sur un serveur Neoffice** (4 GB RAM → OOM-kill garanti). Le build se fait UNIQUEMENT sur GitHub Actions (ubuntu-latest, 16 GB RAM).

### Comment ça marche

1. Modif d'un fichier source (`frontend/...`) en local → `git commit` → `git push origin version-16`. **Ne pas builder localement.**
2. Le workflow `.github/workflows/build-frontend.yml` détecte le push, lance `yarn build` sur ubuntu-latest (~1-2 min) et commit les artefacts back avec un commit `[skip-build] frontend artifacts for <SHA>` (par `github-actions[bot]`).
3. Sur les instances clients, le pipeline d'update fait `git pull` (ramène ton commit + le commit du bot). Quand `bench build --app lms` tourne, il appelle `yarn build` à la racine — **le `package.json` voit les artefacts déjà présents et skip vite** (gate). Plus d'OOM-kill.

### Paths spécifiques

- **Source frontend** : `frontend/`
- **Artefacts vite (commités)** : `lms/public/frontend/`
- **SPA HTML(s) (commités)** : `lms/www/lms.html` + `lms/www/_lms.html`
- **Build script root** : `yarn (`cd frontend && yarn build`)`

### Forcer un rebuild local (si vraiment nécessaire)

```bash
FORCE_REBUILD=1 yarn build
```

### Documentation complète

- Doc canonique : `bvisible/neoffice-devops:main` → `docs/COMMIT-BUILD-PATTERN.md`
- Doc batch migration (12 apps) : même fichier, sections "Apps that have adopted the pattern" + "Edge cases discovered"
- Vault Obsidian : `[[NORA/04-savoir-faire/drive-frontend-build-pattern]]`

### Edge cases spécifiques à lms

- **socket.js**: import statique de `common_site_config.json` non géré côté source. Le workflow GH Action crée un stub `{"socketio_port": 9000}` à `<work>/sites/common_site_config.json` avant le build.
