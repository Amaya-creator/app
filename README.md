# 🏠 KariBe

Prototype d'application de logement étudiant au Maroc : les étudiants trouvent un logement
ou une colocation **directement auprès des propriétaires et des agents**, sans intermédiaire
ni frais abusifs.

Deux types de comptes cohabitent :

- **Étudiant(e)** — inscription avec **n'importe quel e-mail valide** (universitaire ou personnel) ;
- **Propriétaire ou agent immobilier** — inscription libre avec n'importe quel e-mail valide
  (ils ne sont **pas** forcément des étudiants), identifiés par un badge dédié et par leur
  téléphone / documents.

Interface bilingue **Français / الدارجة**, construite avec **Streamlit** et stockée dans un
fichier **SQLite** local (`data/edudar.db`).

---

## 🚀 Démarrage

```bash
pip install -r requirements.txt
streamlit run app.py
```

L'application s'ouvre sur `http://localhost:8501`. La base de données est créée
automatiquement au premier lancement : **l'application démarre vide**, sans aucune donnée
de test.

## 👤 Comptes de démonstration

Aucune donnée fictive n'est créée par défaut. Pour obtenir un jeu complet de démo
(annonces, conversations, signalements) :

```bash
EDUDAR_DEMO=1 streamlit run app.py      # Windows : $env:EDUDAR_DEMO="1"
```

| E-mail | Mot de passe | Rôle |
|---|---|---|
| `salma.benali@um5.ac.ma` | `etudiant2026` | étudiante validée, 1 annonce |
| `youssef.amrani@ufc.ac.ma` | `etudiant2026` | étudiant validé, annonces |
| `khadija.mernissi@gmail.com` | `etudiant2026` | étudiante **en attente** de validation |
| `fatimazahra.elidrissi@gmail.com` | `etudiant2026` | **propriétaire en attente** (ne peut pas publier) |
| `contact@nour-immobilier.ma` | `etudiant2026` | **agence en attente** (ne peut pas publier) |
| `admin@edudar.ma` | `etudiant2026` | **administrateur** (page « Administration ») |

Les comptes de démo n'ont pas de justificatifs : l'admin voit leur dossier « incomplet ».

Pour repartir de zéro : supprimez le dossier `data/` puis relancez l'application.

---

## ✨ Fonctionnalités

### 1. Annonces de logement et de colocation
- **Logement à louer** : réservé aux **propriétaires validés**. Titre, type (chambre, studio,
  appartement, colocation), ville, quartier, adresse, établissement proche (facultatif),
  loyer, caution, charges, surface, nombre de chambres, meublé, équipements (Wi-Fi, eau
  chaude, cuisine, machine à laver, climatisation), date de disponibilité, description,
  **1 à 10 photos**.
- **Je cherche un colocataire** : réservé aux **étudiants** (adresse, caution et photos
  facultatives).
- **Mes annonces** : modifier (photos comprises), marquer comme louée / remettre en ligne,
  supprimer (avec confirmation). Une annonce retirée par la modération ne peut pas être
  remise en ligne par son auteur.
- Liste filtrable par ville, type et loyer maximum (+ recherche, meublé, charges, tri…)
- **Fiche annonce** sur sa propre page, avec lien partageable (`?id=…`) : galerie de
  photos, toutes les informations, contact et signalement. L'adresse exacte et le
  téléphone ne sont visibles que par les membres connectés.
- Score de **fiabilité** (0-100) calculé pour chaque annonce
- **15 villes** et **50 universités / écoles** marocaines dans les menus : universités
  publiques (UM5, UFC, UCA, UIZ Agadir, UM6P…) et grandes écoles (ENCG Agadir, ENCG
  Casablanca, ENSIAS, EMI, ENSA, EST, FST, INPT, INSEA…)

### 2. Inscription sur justificatifs et validation par un administrateur
- Inscription en 2 étapes : choix du profil (**Étudiant** ou **Propriétaire**), puis
  prénom, nom, e-mail personnel, téléphone et mot de passe (tous obligatoires).
- **Étudiant** : carte d'étudiant **ou** attestation d'inscription de l'année en cours.
- **Propriétaire** : CIN recto **et** verso, plus un document lié au logement au choix —
  certificat de propriété (ANCFCC), facture d'eau / d'électricité récente, ou mandat de gestion.
- Fichiers PDF, JPG ou PNG, 5 Mo max ; le type est contrôlé sur le contenu réel du fichier.
- Chaque compte est **en attente** jusqu'à sa validation. Un propriétaire en attente peut se
  connecter mais **pas publier** ; un étudiant en attente peut publier, sans badge vérifié.
- Page **Administration** (admins uniquement) : consultation des documents, validation ou
  refus avec motif. En cas de refus, l'utilisateur voit le motif sur son profil et peut
  envoyer un nouveau document (le compte repasse en attente).
- Documents **chiffrés** (Fernet) dans `data/private_docs/`, jamais servis par Streamlit,
  lisibles uniquement via la page admin ; supprimés avec le compte.

#### Configuration à prévoir

Dans `.streamlit/secrets.toml` (ou en variables d'environnement `EDUDAR_ADMIN_EMAILS` /
`EDUDAR_DOCS_KEY`) :

```toml
admin_emails = ["vous@exemple.com"]          # comptes ayant accès à la page Administration
docs_key = "…"   # python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Sans `docs_key`, une clé locale est générée dans `data/.docs_key` (à éviter en production).
Conservez la clé : sans elle, les documents déjà envoyés deviennent illisibles.

### 3. Messagerie directe, sans intermédiaire
- Bouton **« Contacter le propriétaire »** (ou « Contacter l'auteur » pour une recherche de
  colocataire) sur la fiche annonce ; seuls les **étudiants validés** peuvent démarrer une
  conversation, les deux participants peuvent ensuite répondre
- Une conversation = une annonce + son auteur + l'étudiant ; elle n'est créée qu'au premier
  message envoyé
- Page **« Mes conversations »** : titre de l'annonce, interlocuteur, dernier message,
  pastille de non-lus ; fil chronologique avec date et heure, rafraîchi toutes les 10 s
- Confidentialité vérifiée côté serveur : seuls les deux participants lisent et écrivent
- Une annonce supprimée reste liée à ses conversations (mention « annonce supprimée ») ;
  ses photos, son adresse et les favoris sont effacés
- Aucune commission, aucun intermédiaire

### 4. Calculateur de budget
- Revenus (bourse CNE/CNO, aide familiale, emploi) et dépenses (transport, nourriture…)
- Calcule le **loyer maximum conseillé** (33 % des revenus nets), le reste à vivre et un verdict
  coloré avec conseils spécifiques au contexte marocain

### 5. Signalement d'arnaques
- Signalement depuis chaque annonce (motif + détails)
- Le score de fiabilité chute automatiquement
- **Modération automatique** : une annonce avec 3 signalements ouverts est retirée

### 6. Interface bilingue et thème sombre
- Interface en **français** et en **دارجة** (arabe), commutable à tout moment
- Bouton **🌙 Mode sombre** dans la barre latérale ; au premier chargement, le thème suit
  la préférence système du navigateur (`st.context.theme`)
- Le thème sombre est un simple fichier (`assets/dark.css`) ajouté au CSS de base, sans
  changer le thème natif de Streamlit

### 7. Photos des annonces
- Jusqu'à **10 photos** par annonce (JPG, PNG, WebP, 5 Mo max chacune), 1 minimum pour un logement
- Type (vérifié sur le contenu du fichier) et taille contrôlés, miniature générée côté serveur (Pillow)
- Affichées en vignette sur les cartes et en galerie dans la fiche détail
- Stockées dans `data/images/` (hors version controlée) et supprimées avec l'annonce

---

## 🗂 Structure du projet

```
app/
├── app.py                 # Point d'entrée : thème, langue, navigation
├── requirements.txt
├── assets/style.css       # Habillage (couleurs, cartes, hero)
├── assets/dark.css        # Surcharge du thème sombre
├── assets/logo*.svg       # Logo du menu (clair, sombre, icône)
├── core/
│   ├── db.py              # Schéma SQLite + seed démo (EDUDAR_DEMO=1)
│   ├── i18n.py            # Traductions FR / الدارجة
│   ├── auth.py            # Inscription, connexion, validation des comptes, admins
│   ├── documents.py       # Justificatifs chiffrés (contrôle, stockage, lecture admin)
│   ├── listings.py        # Recherche, droits, validation, modification, favoris, fiabilité
│   ├── listing_form.py    # Formulaire d'annonce (publication et modification)
│   ├── images.py          # Téléversement, miniatures et suppression des photos
│   ├── messaging.py       # Conversations et messages
│   ├── reports.py         # Signalements et modération automatique
│   ├── budget.py          # Logique du calculateur de budget
│   └── ui.py              # Composants visuels partagés
└── views/
    ├── home.py            # Accueil
    ├── listings.py        # Liste filtrable des annonces
    ├── listing_detail.py  # Fiche annonce (page cachée du menu, ?id=…)
    ├── publish.py         # Publication (logement ou recherche de colocataire)
    ├── my_listings.py     # Mes annonces : modifier, louée, supprimer
    ├── inbox.py           # Mes conversations
    ├── budget.py          # Calculateur
    ├── profile.py         # Profil, statut du compte, justificatifs, annonces et favoris
    ├── admin.py           # Validation des comptes (administrateurs)
    ├── account.py         # Connexion
    └── register.py        # Inscription en 2 étapes
```

Le menu latéral (`app.py`) dépend du profil connecté — visiteur, étudiant ou propriétaire
(+ rubrique Administration pour les admins). Toutes les pages restent déclarées mais celles
qui ne concernent pas le profil sont masquées, et une adresse ouverte directement est
redirigée avec un message (« Cette page est réservée aux étudiants », etc.).

## 🔐 Sécurité (état du prototype)

- Mots de passe hachés avec **PBKDF2-HMAC-SHA256** (120 000 itérations + sel aléatoire)
- Aucune vérification d'e-mail n'est imposée : l'identité repose sur les justificatifs
  contrôlés par un administrateur
- Justificatifs chiffrés sur disque ; la base SQLite, elle, n'est pas chiffrée — à remplacer
  par une vraie base
  (Supabase, PostgreSQL…) avant toute mise en production

## 🧭 Pistes pour la suite

- Stockage des photos sur un cloud (S3 / Supabase Storage)
- Carte des logements (folium / pydeck) et calcul de distance fac ↔ logement
- Avis et notation entre étudiants
- Contrat de colocation générable en PDF
- Déploiement sur Streamlit Community Cloud
