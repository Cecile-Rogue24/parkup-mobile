# Parkup

Application web de gestion intelligente de parking commercial : plan des places en temps réel, réservation par QR Code, contrôle d'accès pour les agents et pilotage pour les exploitants.

**Stack** : Django (templates côté serveur) · Tailwind CSS · HTMX · Django Unfold (Super Admin) · Chart.js · Lucide (icônes)

Ce dépôt contient le **gabarit Django fidèle aux maquettes** : modèles, vues, URLs et templates des trois parcours, avec un jeu de données de démonstration. Il sert de base de départ pour la phase de codage.

## Démarrage rapide

```bash
python -m venv .venv && source .venv/bin/activate      # Windows : .venv\Scripts\activate
pip install -r requirements/dev.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_demo          # données de démonstration
python manage.py runserver
```

Ouvrir http://localhost:8000. Mot de passe de tous les comptes de démo : `parkup2026`.

| Rôle | Identifiant | Interface |
|---|---|---|
| Automobiliste | `aicha.nkoulou@mail.cm` | `/app/` (mobile) |
| Agent de contrôle | `marcel` | `/agent/` (tablette / ordinateur) |
| Exploitant | `olympe` | `/exploitant/` (ordinateur) |
| Super Admin | `admin` | `/admin/` (Django Admin + Unfold) |

La connexion (`/compte/connexion/`) redirige chaque utilisateur vers l'interface de son rôle. `python manage.py seed_demo --reset` recrée les données (les heures de démo sont relatives à l'instant du lancement).

## Déploiement de démonstration

Le fichier `render.yaml` à la racine du dépôt configure un déploiement Render avec PostgreSQL, HTTPS et les données de démonstration. Importer le dépôt GitHub privé dans Render via **New > Blueprint**. Le service gratuit peut mettre environ une minute à redémarrer après une période d'inactivité; ouvrir le lien quelques minutes avant la présentation. La base gratuite Render expire après 30 jours. Les identifiants de démonstration sont publics : ne pas y stocker de données réelles.

## Feuille de style (Tailwind)

Le CSS compilé est fourni (`static/css/app.css`). Pour le régénérer après avoir modifié des templates :

```bash
npm install
npm run dev:css      # surveille les changements   |   npm run build:css pour une build unique
```

Entrée : `static/src/input.css` (jetons de couleur, composants des maquettes mobile et agent). La couleur de marque est l'indigo `#4F46E5`.

## Structure

```
config/            réglages, URLs
apps/
  core/            noyau : permissions par rôle, balises de gabarit (icônes, illustrations), menus, commande seed_demo
  accounts/        utilisateur (rôle), connexion, inscription
  parkings/        Site, Zone, Place (statuts libre / réservée / occupée / maintenance)
  pricing/         Tarif (horaire par type, forfait journée, pénalité, tolérance)
  reservations/    Vehicle, Reservation, Payment + services métier (devis, paiement, prolongation, annulation)
  access/          Passage (résultat du contrôle), Incident
  alerts/          Alert
  automobiliste/   interface mobile
  agent/           interface agent
  exploitant/      interface exploitant
templates/         base, mobile/, accounts/, automobiliste/, agent/, exploitant/
static/            css (compilé), src (Tailwind), vendor (htmx, chart.js)
docs/              architecture et correspondance maquettes <-> code
```

## Tests et qualité

```bash
python manage.py test        # règles tarifaires, rôles, réservation → paiement → pass, contrôle d'accès
ruff check .
```

La CI GitHub (`.github/workflows/ci.yml`) lance ces vérifications à chaque Pull Request.

## Ce qui est réel, ce qui reste à faire

| Fonction | État |
|---|---|
| Plan des places, statuts rafraîchis toutes les 10 s (HTMX), réservation, calcul du coût | Fonctionnel |
| Pass avec vrai QR code, prolongation, annulation | Fonctionnel |
| Application automobiliste installable (PWA), mode autonome et écran hors ligne | Fonctionnel ; les pages personnelles nécessitent une connexion |
| Contrôle agent : vérification QR / plaque, règle de dépassement, pénalité, ouverture de barrière (enregistrement du passage) | Fonctionnel |
| Entrée sans réservation, signalement d'incident, historique | Fonctionnel |
| Tableau de bord, places (maintenance), tarifs, alertes, incidents, zones, sites, clients | Fonctionnel, lecture de la base |
| **Paiement Mobile Money (Orange Money, MTN MoMo)** | Simulé : brancher les API dans `apps/reservations/services.py` (`pay`) |
| **Scan caméra** | `BarcodeDetector` (Chrome / Android). Prévoir une bibliothèque de repli pour les autres navigateurs |
| **Barrière physique** | Seul le passage est enregistré : à relier au contrôleur matériel |
| Courbe « affluence de la semaine » | Valeurs d'exemple (une seule journée de données en démo) |
| Aide, Rôles et permissions, Notifications, Intégrations (exploitant) | Pages statiques issues de la maquette |
| Mot de passe oublié, notifications push / SMS | Non implémentés |

## Workflow Git

`main` (stable) · `develop` (intégration) · branches `feature/<sujet>` · commits `feat:`, `fix:`, `docs:`, `test:` · Pull Request relue par un autre membre.

## Crédits et licences

Interface adaptée du template Cleopatra (MIT), icônes Lucide (ISC), Chart.js (MIT), HTMX (BSD), Tailwind CSS (MIT). Voir `THIRD_PARTY_NOTICES.md`. La licence du projet Parkup reste à choisir par l'équipe.
