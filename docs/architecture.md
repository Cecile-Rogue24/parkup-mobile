# Architecture

## Principes
- Monolithe Django, rendu côté serveur. HTMX remplace des fragments de page (plan des places, résultat du scan) sans rechargement.
- Une app Django par domaine métier (`parkings`, `pricing`, `reservations`, `access`, `alerts`) et une app par interface (`automobiliste`, `agent`, `exploitant`).
- Les règles métier vivent dans `apps/reservations/services.py` (pas dans les vues) pour être testées.
- Les permissions passent par le décorateur `role_required` (`apps/core/permissions.py`). L'Exploitant est le Super Admin.

## Modèle de données
`Site 1—n Zone 1—n Place` · `Site 1—1 Tarif` · `User 1—n Vehicle` · `User 1—n Reservation n—1 Place` · `Reservation 1—n Payment` · `Passage n—1 Reservation (facultatif)` · `Incident` · `Alert n—1 Site`.

Statuts : `Place` = libre / réservée / occupée / maintenance · `Reservation` = en attente / active / terminée / annulée / expirée · `Passage` = autorisé / refusé / sans réservation.

## Parcours automobiliste (`/app/`) — mobile
| Écran de la maquette | URL | Vue | Template |
|---|---|---|---|
| Connexion | `/compte/connexion/` | `accounts.views.ParkupLoginView` | `accounts/login.html` |
| Inscription | `/compte/inscription/` | `accounts.views.signup` | `accounts/signup.html` |
| Plan des places | `/app/` | `automobiliste.views.plan` | `automobiliste/plan.html` + `_plan_body.html` (HTMX) |
| Réservation | `/app/reserver/<place>/` | `reserve`, `quote_view` (coût en direct) | `reserve.html`, `_quote.html` |
| Paiement | `/app/paiement/<id>/` | `payment` | `payment.html` |
| Pass QR | `/app/pass/<id>/` | `pass_view`, `extend_view`, `cancel_view` | `pass.html` |
| Mes réservations | `/app/reservations/` | `my_reservations` | `reservations.html` |
| Notifications | `/app/notifications/` | `notifications` | `notifications.html` |
| Profil et véhicules | `/app/profil/` | `profile` | `profile.html` |

L'interface automobiliste est installable comme application Web progressive : son manifeste et son service worker sont limités à `/app/`. Le service worker met en cache les ressources statiques et un écran hors ligne générique, jamais les pages contenant des données personnelles. Les réservations et paiements nécessitent une connexion.

## Parcours agent (`/agent/`) — tablette / ordinateur
| Écran | URL | Vue | Template |
|---|---|---|---|
| Tableau de bord | `/agent/` | `dashboard` | `agent/dashboard.html` + `_passages.html` |
| Contrôle d'accès | `/agent/scanner/` | `scan`, `lookup` (HTMX), `open_gate` | `agent/scan.html` + `_scan_result.html` |
| Entrée sans réservation | `/agent/entree/` | `walk_in` | `agent/walkin.html` |
| Signaler un incident | `/agent/incident/` | `incident` | `agent/incident.html` |
| Historique | `/agent/historique/` | `history` | `agent/history.html` |

Règle de contrôle (`agent.views._verdict`) : une réservation active dont l'heure de fin (plus la tolérance du site) n'est pas dépassée donne « Accès autorisé ». Au-delà, « Ticket invalide / expiré » avec une pénalité = pénalité horaire × heures entamées.

## Parcours exploitant (`/exploitant/`) — ordinateur
Le menu latéral est défini dans `apps/core/context_processors.py` (`EXPLOITANT_MENU`). Les pages en liste (alertes, réservations, agents, incidents, zones, clients, journal d'audit) utilisent un gabarit générique : une vue construit un dictionnaire `page` (titre, KPI, filtres, colonnes, lignes) avec les constructeurs de `apps/exploitant/pages.py`, rendu par `exploitant/table_page.html`. Les actions (traiter une alerte, changer le statut d'un incident, activer une zone, mettre une place en maintenance) sont des `hx-post` qui rafraîchissent la page.

## Composants visuels
- Icônes : `{% lucide "nom" 18 %}` (fichiers SVG dans `apps/core/lucide/`).
- Illustrations : `{% logo %}`, `{% scene %}`, `{% site_thumb %}`, `{% bay %}`, `{% cam_view %}`, `{% barrier %}`, `{% carglyph %}`, `{% plate %}`, `{% badge %}` (voir `apps/core/templatetags/parkup.py` et `illustrations.py`). Pour remplacer une illustration par une vraie photo, remplacer l'appel de balise par une balise `<img>`.

## Pistes pour la suite
1. Brancher les API Mobile Money et gérer les paiements en attente.
2. Libérer automatiquement les places à l'expiration des réservations (tâche planifiée) et générer les alertes de dépassement.
3. Historiser les passages sur plusieurs jours pour la courbe hebdomadaire.
4. Remplacer les pages statiques (rôles, notifications, intégrations) par de vrais formulaires.
5. Traduire / internationaliser si le projet sort de la zone francophone.
