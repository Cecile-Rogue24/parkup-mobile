# Notice d’utilisation de Parkup

Ce guide décrit l’utilisation de l’interface web actuellement disponible dans Parkup. L’application propose des parcours distincts pour les automobilistes, les agents de contrôle et les exploitants. Les fonctions en cours de développement ou simulées sont signalées afin de ne pas les confondre avec des fonctions opérationnelles.

## 1. Accéder à l’application

1. Ouvrir l’adresse de Parkup fournie par l’administrateur.
2. Se connecter sur `/compte/connexion/` avec son compte, ou créer un compte automobiliste depuis `/compte/inscription/`.
3. Après connexion, l’application redirige l’utilisateur vers l’espace associé à son rôle.
4. Pour quitter sa session, utiliser l’action de déconnexion. Elle envoie une requête POST ; ne pas se contenter de partager son appareil sans se déconnecter.

En environnement local, le démarrage technique est décrit dans le `README.md`. Les comptes de démonstration et leur mot de passe n’existent que si le jeu de données de démo a été chargé ; ne pas réutiliser ces identifiants en production.

## 2. Automobiliste — `/app/`

### Consulter les places

- Ouvrir le plan des places.
- Choisir un site, une zone et un type de place.
- Le plan affiche les places et leur état. Une partie du plan est actualisée avec HTMX.
- Le tarif horaire de la place sélectionnée est affiché lorsqu’une place libre est disponible.

Le plan actuel présente principalement l’état courant des places. La disponibilité complète sur un créneau demandé doit être confirmée dans l’interface avant réservation ; l’API de recherche de créneau n’est pas encore livrée.

### Réserver une place

1. Sélectionner une place disponible et ouvrir le formulaire de réservation.
2. Indiquer le créneau, la durée et la plaque du véhicule.
3. Vérifier le montant affiché puis valider.
4. Effectuer le paiement proposé pour accéder au pass de réservation.
5. Conserver le pass et son QR code : il est présenté à l’agent lors du contrôle.

La référence/code de réservation sert également de solution de saisie si le scan du QR n’est pas disponible. Le paiement Mobile Money est simulé dans la version actuelle : aucune transaction Orange Money ou MTN réelle n’est effectuée.

### Consulter ou gérer une réservation

- « Mes réservations » permet de retrouver les réservations associées au compte.
- Le pass affiche le QR code et le temps restant.
- La prolongation et l’annulation sont accessibles depuis les actions du pass lorsqu’elles sont proposées.
- Le profil permet d’ajouter un véhicule et sa plaque.

Les règles de frais d’annulation, de remboursement, de no-show et les limites temporelles restent dépendantes de la version des services métier installée. Vérifier les conditions affichées par l’exploitant avant d’effectuer une opération.

## 3. Agent de contrôle — `/agent/`

L’espace agent est prévu pour un téléphone, une tablette ou un ordinateur.

### Contrôler une réservation

1. Ouvrir « Scanner ».
2. Scanner le QR avec un navigateur compatible ou saisir le code/la plaque dans le champ de vérification.
3. Lire le résultat affiché : accès autorisé ou refusé, et motif éventuel.
4. Utiliser l’action d’ouverture uniquement après vérification du résultat.

Le contrôle enregistre un passage. L’ouverture est une opération logicielle enregistrée : elle ne commande pas à elle seule une barrière physique.

### Enregistrer une entrée sans réservation

1. Ouvrir « Entrée ».
2. Choisir le type de place et la durée proposée.
3. Saisir la plaque et le mode de paiement demandé.
4. Valider l’entrée et vérifier le résumé affiché.

Avant de confirmer, vérifier soigneusement la plaque, le type de place, la durée et le montant. Les paiements Mobile Money demeurent simulés.

### Signaler un incident et consulter l’historique

- Dans « Incident », choisir un type, préciser le lieu et décrire le problème ; signaler l’urgence si nécessaire, puis envoyer.
- Dans « Historique », filtrer les passages et rechercher une plaque pour retrouver les opérations récentes.

## 4. Exploitant — `/exploitant/`

L’exploitant supervise les sites et dispose de l’accès administrateur.

- **Tableau de bord** : consulter les indicateurs disponibles, l’activité et les réservations récentes.
- **Sites / Zones / Places** : consulter les sites et zones, vérifier les places et basculer une place en maintenance lorsque l’action est disponible.
- **Tarifs** : consulter ou modifier les champs tarifaires disponibles, puis enregistrer. Toute modification de grille peut avoir un effet sur les nouveaux calculs ; les montants déjà enregistrés ne doivent pas être considérés comme recalculés automatiquement.
- **Réservations / Clients / Agents** : consulter les informations de suivi.
- **Incidents / Alertes** : consulter les signalements et faire évoluer leur statut ou les marquer comme traités.
- **Journal d’audit** : consulter les événements d’administration visibles dans la version actuelle.
- **Administration Django** : ouvrir `/admin/` avec un compte exploitant autorisé. Les modifications réalisées depuis l’admin ont des effets réels sur les données ; les effectuer avec précaution.

Les indicateurs de certaines pages peuvent encore contenir des données de démonstration. Ne pas s’en servir comme relevé comptable définitif.

## 5. États et précautions d’utilisation

- **Libre** : place présentée comme disponible selon l’état actuel.
- **Occupée** : un véhicule est enregistré comme présent.
- **Maintenance** : la place est indisponible jusqu’à sa remise en service.
- **Réservée** : l’interface peut montrer cet état lorsque la place est associée à une réservation. La cible fonctionnelle prévoit que cet état soit calculé à l’affichage plutôt que conservé comme état de place.
- Une réservation, un paiement et une occupation de place sont des informations liées, mais distinctes. Un paiement ne signifie pas à lui seul que le véhicule est entré ou sorti.
- Contrôler les informations avant paiement ou validation. En cas d’erreur, contacter l’exploitant ; ne pas créer une opération supplémentaire pour tenter de corriger la première.
- Protéger les identifiants et les QR codes. Un QR de r��servation ne doit être transmis qu’à la personne autorisée à utiliser le véhicule/réservation.

## 6. Fonctions non disponibles ou à confirmer

Cette notice couvre l’interface web actuellement présente dans le dépôt. À la rédaction du guide, les fonctions suivantes ne doivent pas être supposées disponibles :

- API REST `/api/v1/`, authentification JWT et documentation Swagger ;
- écran complet de sortie/encaissement, reçu imprimable et clôture de caisse journalière ;
- intégration réelle aux services Orange Money ou MTN MoMo ;
- commande planifiée de traitement des no-shows ;
- garantie de disponibilité sur tout créneau avec gestion complète des chevauchements ;
- commande d’une barrière physique ou intégration IoT opérationnelle ;
- audit métier immuable couvrant toutes les opérations critiques.

Pour obtenir de l’aide, transmettre à l’exploitant l’heure de l’opération, le site, la place et la référence de réservation ou d’incident. Ne jamais transmettre un mot de passe.
