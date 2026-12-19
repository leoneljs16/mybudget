# MyBudget

Application Android de gestion de budget personnel, 100 % hors ligne et entièrement en français. MyBudget aide à suivre ses revenus, ses dépenses, ses budgets, son épargne, ses dettes et créances, avec statistiques, calendrier financier, notifications locales, sauvegardes et exports PDF/CSV.

Version : **1.0.0**

## Fonctionnalités

- **Revenus et dépenses** : saisie rapide, catégories prédéfinies, moyens de paiement, notes, recherche, filtres par type, période et catégorie.
- **Budgets mensuels par catégorie** : plafonds, suivi de consommation, alertes à 70 %, 90 % et 100 %, détection des conflits de budget.
- **Épargne** : objectifs avec montant cible et échéance facultative, dépôts, retraits, progression et historique.
- **Dettes et créances** : suivi des sommes à rembourser et à encaisser, échéances, paiements partiels, clôture et réouverture.
- **Transactions récurrentes** : quotidienne, hebdomadaire, mensuelle ou annuelle, génération automatique des échéances, pause et reprise.
- **Tableau de bord** : solde disponible, revenus, dépenses, épargne, budgets, dettes, évolution sur 6 mois et transactions récentes.
- **Statistiques** : analyse par période, variations, graphiques en barres, courbes et répartition par catégorie.
- **Calendrier financier** : mouvements et échéances par jour, navigation mensuelle.
- **Devises** : MGA (par défaut), EUR, USD et GBP, avec stockage des montants en entiers en unités mineures.
- **Sécurité** : code PIN haché en PBKDF2, verrouillage manuel ou automatique, masquage des montants.
- **Thème clair / sombre** et interface mobile Material Design (bleu nuit, vert émeraude, blanc).
- **Sauvegarde et restauration** : sauvegardes JSON locales, restauration atomique, liste des sauvegardes disponibles.
- **Exports** : CSV UTF-8 (séparateur `;`) et rapports PDF mensuels/annuels générés sans dépendance externe.
- **Notifications locales** : alertes budget, objectif atteint, échéance de dette proche et rappel de saisie.

## Confidentialité et permissions

- L'application fonctionne **sans Internet** et ne demande pas la permission `INTERNET`.
- Les données sont stockées localement dans une base SQLite `mybudget.db` dans le dossier privé de l'application.
- Les sauvegardes JSON et exports sont créés dans le stockage local de l'application. Sur Android, ils peuvent être copiés dans Téléchargements ou partagés via la feuille de partage système.
- Le code PIN protège l'accès à l'interface (PBKDF2 + sel), mais la base SQLite et les sauvegardes JSON **ne sont pas chiffrées**. Ne partagez pas vos sauvegardes avec des tiers non fiables.
- Le masquage des montants est visuel uniquement.
- Permissions Android demandées : `POST_NOTIFICATIONS` (Android 13+), `READ_EXTERNAL_STORAGE` et `WRITE_EXTERNAL_STORAGE` (anciennes versions pour les sauvegardes/exports).

## Stack technique

- Python 3
- Kivy 2.3.1
- KivyMD 1.2.0
- SQLite (module standard `sqlite3`)
- Buildozer / python-for-android pour l'APK Android
- pytest pour les tests backend

## Structure du projet

```text
.
├── main.py                 # Application KivyMD, navigation et cycle de vie
├── config.py               # Constantes, catégories par défaut, réglages
├── buildozer.spec          # Configuration de compilation Android
├── requirements.txt        # Dépendances pour le développement local
├── assets/
│   ├── icon.png            # Icône de l'application
│   └── presplash.png       # Écran de démarrage
├── components/             # Thème, composants UI, cartes, graphiques, dialogues
├── screens/                # Écrans (tableau de bord, transactions, budgets, etc.)
├── services/               # Finance, récurrences, notifications, exports, sauvegardes
├── database/               # Accès SQLite et migrations
├── utils/                  # Dates, montants, sécurité, intégrations Android
├── tests/                  # Tests automatisés du backend
└── .github/workflows/      # Workflow GitHub Actions de tests et compilation APK
```

## Lancer localement sur ordinateur

Prérequis : Python 3.11 ou 3.12 recommandé, avec un environnement graphique disponible.

```bash
python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

Sur une machine sans écran, utilisez par exemple `xvfb-run python main.py`.

Les données locales sont enregistrées dans `~/.mybudget/`.

## Lancer les tests

```bash
python -m pytest tests -q
```

La suite couvre la base de données, les calculs financiers, les récurrences, les notifications, les sauvegardes/restaurations, les exports CSV/PDF, les montants, les dates et la sécurité PIN.

## Obtenir l'APK Android avec GitHub Actions

Aucun Android Studio ni SDK Android local n'est nécessaire : la compilation se fait dans le cloud via GitHub Actions.

1. Créez un dépôt GitHub (public ou privé), puis poussez le projet sur la branche `main` ou `master` :

   ```bash
   git init
   git add .
   git commit -m "Initial commit: MyBudget"
   git branch -M main
   git remote add origin https://github.com/VOTRE_COMPTE/VOTRE_DEPOT.git
   git push -u origin main
   ```

2. Le workflow **Build Android APK** démarre automatiquement à chaque push (ou manuellement depuis l'onglet **Actions** > **Build Android APK** > **Run workflow**).

3. Le job `Tests backend` s'exécute d'abord, puis le job `APK debug` construit l'application avec Buildozer.

4. Une fois le workflow terminé (la première compilation peut prendre 20 à 45 minutes), ouvrez le résumé du workflow et téléchargez l'artefact **`mybudget-apk-debug`**. Celui-ci contient le fichier `bin/mybudget-1.0.0-...-debug.apk`.

5. Installez l'APK sur un téléphone Android :
   - copiez l'APK sur le téléphone et ouvrez-le après avoir autorisé les installations de sources inconnues ; ou
   - avec ADB : `adb install -r bin/mybudget-1.0.0-...-debug.apk`.

L'artefact est conservé pendant 30 jours. Les builds suivants réutilisent le cache Buildozer pour être plus rapides.

## Signature et publication

- Le workflow produit un **APK debug** signé avec la clé de debug générée par Buildozer. Il convient pour les tests et l'installation directe, pas pour une publication sur le Play Store.
- Aucun mot de passe, keystore ou secret n'est stocké dans le dépôt.
- Pour une version release signée, créez votre propre keystore, stockez-le avec ses mots de passe dans les **GitHub Secrets**, puis ajoutez une étape de compilation `buildozer android release` et une signature `apksigner`. Ne commitez jamais un fichier `.keystore` ou `.jks`.

## Dépannage

- **Le workflow échoue pendant la compilation** : relancez-le, la première compilation télécharge le SDK/NDK Android et peut être longue ou sensible au réseau. Consultez les logs du job `APK debug`.
- **Buildozer local** : `buildozer -v android debug` nécessite Java 17, les outils de compilation listés dans le workflow et plusieurs gigaoctets d'espace disque. La méthode recommandée reste GitHub Actions.
- **Téléchargements** : les artefacts GitHub Actions expirent après 30 jours ; téléchargez l'APK dès que le workflow est vert.
- **Partage/export Android** : si le partage direct échoue selon le constructeur, utilisez l'export dans Téléchargements ou la sauvegarde locale.
- **Notifications** : sur Android 13+, acceptez la permission de notifications demandée par l'application ; les alertes sont locales et ne nécessitent aucun serveur.
