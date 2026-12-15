# Babi Transit — Parcours utilisateurs

## 1. Rechercher un itinéraire

```mermaid
flowchart TD
    A[Ouverture de la PWA] --> B[Champ « Où vas-tu ? »<br/>+ raccourcis : Près de moi, récents, fréquents]
    B --> B2[Bouton « Choisir sur la carte »<br/>en secours]
    B2 --> F2[L'usager touche l'arrêt ou le point]
    F2 --> E
    B --> C{Départ connu ?}
    C -- position GPS --> D[Départ = ma position]
    C -- texte --> E[Résolution du lieu]
    B --> F[Destination en texte libre]
    F --> E
    E --> G{Lieu ambigu ?}
    G -- oui --> H[3 propositions max<br/>avec commune + mini-carte]
    H --> I[L'usager choisit]
    G -- non --> J[Calcul d'itinéraire]
    I --> J
    D --> J
    J --> K[1 à 3 itinéraires<br/>durée · correspondances · prix]
    K --> L[Détail pas à pas + carte]
    L --> M[Partager le lien / Enregistrer hors ligne]
```

1. L'usager ouvre l'app : le champ « Où vas-tu ? » est en premier, avec des raccourcis (« Près de moi », arrêts récents, destinations fréquentes).
2. Le départ est sa position par défaut, modifiable.
3. Il tape sa destination en langage courant. S'il ne trouve pas le nom, il touche « Choisir sur la carte » et sélectionne un arrêt ou un point (mode de secours).
4. Si le lieu est ambigu, l'app propose jusqu'à 3 choix avec la commune et une mini-carte.
5. L'app propose 1 à 3 itinéraires, triés par durée, avec le nombre de correspondances et le prix estimé.
6. Le détail montre chaque étape : marcher, monter, descendre, sur une carte animée.

## 2. Signaler un prix

```mermaid
flowchart LR
    A[Fin d'un trajet<br/>ou page d'une ligne] --> B[« Combien tu as payé ? »]
    B --> C[Montant en FCFA<br/>boutons rapides 200/300/500…]
    C --> D[Tronçon pré-rempli<br/>départ → arrivée]
    D --> E[Heure ajoutée automatiquement]
    E --> F{Prix cohérent ?}
    F -- oui --> G[Merci + prix mis à jour, « non confirmé » ou « confirmé » selon RG03]
    F -- anormal --> H[Accepté, « prix en cours de vérification » (non affiché)]
```

## 3. Corriger la carte

```mermaid
flowchart LR
    A[Page d'une ligne ou carte] --> B[« Signaler un problème »]
    B --> C{Type}
    C --> C1[Arrêt manquant :<br/>pointer sur la carte + nom]
    C --> C2[Arrêt déplacé :<br/>glisser le point]
    C --> C3[Ligne qui n'existe plus]
    C --> C4[Nouvelle ligne :<br/>départ, arrivée, type]
    C1 & C2 & C3 & C4 --> D[File de modération]
    D --> E{Admin}
    E -- valide --> F[Nouvelle version des données]
    E -- rejette --> G[Notification au contributeur]
```

## 4. Administration

1. L'admin ouvre la file des signalements, triée par nombre de confirmations.
2. Il compare avec la carte et les autres signalements proches.
3. Il valide, fusionne ou rejette.
4. Chaque validation crée une nouvelle version des données (historique conservé).

---

[← Index du PRD](./README.md)
