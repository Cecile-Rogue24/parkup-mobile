# État des lieux — Exigences F-01 à F-12

## Synthèse

Ce document est établi à partir de l'arborescence du dépôt, des modèles, des vues, des templates, des migrations et des tests disponibles au démarrage du Lot 1.

## Exigences fonctionnelles

| Exigence | État | Éléments vérifiés / fichiers concernés | Travail restant |
|---|---|---|---|
| F-01 — Sites, zones, places typées | Partiel | `apps/parkings/models.py`, vues exploitant dans `apps/exploitant/views.py`, écrans `templates/exploitant/places.html` et `zones.html` | Ajouter la création/modification complète et un statut calculé « réservée » sans stockage. |
| F-02 — Recherche par créneau | Manquant | Plan dans `apps/automobiliste/views.py` ; pas de calcul de disponibilité sur un intervalle | Implémenter le chevauchement, la zone active, la maintenance et le tarif exact. |
| F-03 — Réservation avec QR | Partiel | `apps/reservations/models.py`, `apps/reservations/services.py`, `apps/automobiliste/views.py` | Remplacer ou compléter le code par `reference` RSV-XXXX et `token_qr` UUID, verrouiller les chevauchements. |
| F-04 — Annulation/no-show | Partiel | `cancel()` dans `apps/reservations/services.py`, statut `EXPIREE` existant | Frais d'annulation, no-show à 30 min, annulation parking/remboursement, commande cron. |
| F-05 — Sessions et sortie | Partiel | `apps/access/services.py`, `apps/reservations/services.py`, écrans agent | Introduire/adapter le modèle Session, sortie agent, paiement du solde, vérification complète des contraintes concurrentes. |
| F-06 — Tarification | Partiel | `apps/pricing/services.py`, `apps/pricing/models.py`, `apps/pricing/tests.py` | Ajouter nuit, week-end, abonnements, ticket perdu, annulation/no-show et au moins 20 cas unitaires. |
| F-07 — Encaissement/reçus/clôture | Manquant | `apps/reservations/models.py` contient `Payment` mais pas de `Reçu` ni clôture | Ajouter reçus, écran agent, clôture par agent/jour, droits. |
| F-08 — QR/incident/passage | Partiel | `apps/access/models.py`, `apps/agent/views.py`, `apps/access/services.py` | Harmoniser les références, horodatage, site/lieu/agent et sorties/encaissement. |
| F-09 — JWT et DRF | Manquant | Aucun DRF/SimpleJWT/drf-spectacular dans `requirements/base.txt` ; aucune route `/api/v1/` dans `config/urls.py` | Ajouter stack API, permissions réutilisables, vues fines et Swagger. |
| F-10 — Journal activité | Manquant | Django `LogEntry` est utilisé comme historique admin, mais il ne remplace pas le journal métier immuable | Créer `JournalActivite`, interdire modification/suppression et page exploitant. |
| F-11 — KPI exploitant | Partiel | `apps/exploitant/views.py` | Remplacer la série hebdomadaire factice et calculer revenus, occupation, pointe et durée moyenne sur les données réelles. |
| F-12 — IoT | Manquant | Aucun endpoint/simulateur identifié | Ajouter endpoint système authentifié, modèle de traitement et script simulateur. |

## API `/api/v1/`

| Endpoint | État | Implémentation actuelle |
|---|---|---|
| `POST auth/login/` | Manquant | Pas de route DRF/SimpleJWT. |
| `POST auth/refresh/` | Manquant | Pas de route DRF/SimpleJWT. |
| `GET parking/sites/{id}/places-libres/` | Manquant | Recherche web présente mais sans créneau ni API JSON. |
| `POST reservations/` | Manquant | Service web `apps/reservations/services.py`, sans sérialiseur/API. |
| `POST reservations/{id}/annuler/` | Manquant | Annulation web partielle, sans API ni frais complets. |
| `POST sessions/entree/` | Partiel | `apps/access/services.py` contient une logique similaire côté agent. |
| `POST sessions/{id}/sortie/` | Partiel | Calcul de sortie dans `apps/pricing/services.py` et `apps/reservations/services.py`. |
| `POST paiements/` | Partiel | Paiements web présents, aucun reçu ni API dédiée. |
| `GET caisse/cloture/` | Manquant | Aucun modèle ou service de clôture. |
| `GET/PATCH parking/sites/{id}/tarifs/` | Partiel | Écran exploitant existant mais aucune API ni historisation. |
| `GET operations/statistiques/` | Partiel | KPI en HTML dans `apps/exploitant/views.py`, sans endpoint API. |
| `POST iot/capteurs/evenement/` | Manquant | Aucun routeur/endpoint. |

## Hypothèses et écarts

- Le modèle existant `Payment` est conservé et complété plutôt que remplacé.
- `Place.Status.RESERVEE` existant sera conservé temporairement pour compatibilité, mais le cahier exige qu'il soit calculé à l'affichage ; une migration ultérieure sera prévue.
- Le rôle `CLIENT` sera représenté par `User.Role.AUTOMOBILISTE` de façon cohérente avec l'existant.
- Les montants sont représentés comme des entiers positifs en FCFA.
- Les migrations historiques contenant « borne électrique » sont conservées pour préserver l'historique, mais les modèles, choix et données actuels ne doivent plus exposer de borne.
- La page `/admin/` reste réservée à l'exploitant Super Admin.

## Commandes de vérification

```powershell
python manage.py makemigrations --check --dry-run
python manage.py test
ruff check .
```
