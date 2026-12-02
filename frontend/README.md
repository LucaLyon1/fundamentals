# Frontend : écran des constituants

React, Vite et TypeScript. La direction artistique est celle de [DESIGN.md](../DESIGN.md), et le comportement attendu est décrit par les specs `index-navigation` et `screener-table` (dans `openspec/`).

## Installation

```powershell
cd frontend
npm install
```

## Développement

Le front a besoin de l'API. Lancez-la dans un premier terminal (voir [backend/README.md](../backend/README.md)) :

```powershell
cd backend
.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload
```

Puis le front, dans un second terminal :

```powershell
cd frontend
npm run dev
```

Ouvrez ensuite http://localhost:5173. Le serveur Vite relaie les appels `/api` vers `http://127.0.0.1:8000` : il n'y a ni CORS à gérer ni URL à configurer.

## Tests

```powershell
npm test
```

Les tests utilisent Vitest, jsdom et Testing Library, sans réseau. Les réponses de l'API viennent de fixtures enregistrées dans `src/__fixtures__/`.

## Build

```powershell
npm run build
```

Le résultat est produit dans `dist/`. Le déploiement est hors périmètre pour l'instant.

## Où changer quoi

| Besoin | Fichier |
|---|---|
| Nom de l'application (provisoire), intervalle d'interrogation | `src/config.ts` |
| Colonnes du tableau (en-têtes, unités, rendu, tri) | `src/columns.tsx` |
| Textes des infobulles | `src/help.ts` |
| Couleurs et typographie | `src/styles/tokens.css` |
