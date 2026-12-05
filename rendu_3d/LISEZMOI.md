# Rendu 3D de la fourmilière (Blender)

Ce dossier transforme le graphe du projet en un **diorama** 3D animé dans Blender (testé avec Blender 5.3) : une
maquette de sable posée sur un socle en bois.

- **Le diorama :** un bloc de sable orangé et tacheté, posé sur un socle en bois verni. Sur les côtés, on voit les
  couches de terre.
- **Les salles et les tunnels :** juste **un peu creusés** dans le sable, assez pour qu'on les voie, pas plus.
  - Chaque salle est un creux rond à fond plat.
  - Chaque tunnel est un chemin creusé avec une pente douce et un petit bourrelet de sable sur les bords.
- **Le décor :**
  - de gros rochers couverts de mousse et plein de petits cailloux moussus ;
  - des champignons crème mouchetés de rose et des bouquets de champignons corail ;
  - des touffes d'herbe vert tendre ;
  - quelques racines vernies qui font une arche au-dessus des chemins.
- **Le monde miniature :**
  - de **grandes arches** au-dessus des chemins : arches de pierres moussues (avec de la mousse qui pend et
    des gouttes de rosée), racines torsadées couvertes de lierre, branches mortes avec des champignons en
    console. Elles sont assez hautes pour que les fourmis passent dessous, et leurs pieds restent hors des
    chemins ;
  - des **bouquets de champignons lumineux** (turquoise, vert ou bleu) qui éclairent le sable autour d'eux ;
  - des **lucioles** qui flottent et clignotent chacune à son rythme ;
  - une **lumière de fin d'après-midi**, chaude et rasante, et une **brume légère** au ras du sable.

  - et plein de petits détails à découvrir de près : grains de sable, plaques de mousse, feuilles mortes,
    brindilles, trèfles, petites fleurs, glands, fougères miniatures, coccinelles et escargots.

  Le décor ne bouche jamais un chemin ni une salle.
- **Le marécage :** au milieu du plateau, une mare peu profonde recouvre les salles et les tunnels du marécage.
  - Des roseaux et des massettes poussent sur la boue sombre du bord.
  - Des nénuphars, parfois fleuris, flottent entre les chemins, jamais au-dessus des fourmis.
  - **La couleur de l'eau montre le remplissage** : bleue quand le marécage est vide, olive quand il est bientôt
    plein (75 %), brun-rouge quand il est plein. Le compteur « Marécage : 6 / 8 fourmis » s'affiche avec les
    autres chiffres.
- **Les fourmis** marchent debout, sur deux pattes, avec quatre bras. Leurs jambes et leurs bras se balancent quand
  elles avancent, et elles portent les graines au-dessus de la tête. On les reconnaît tout de suite :
  - **exploratrice** : une fourmi toute simple ;
  - **pompier** : un masque à gaz, et sur le dos un réservoir jaune avec un canon qui aspire l'acide ;
  - **guerrière** : un casque militaire, une cartouchière et des grenades attachées sur le dos.
- **La simulation :** les fourmis, l'acide, les phéromones et la nourriture suivent la **vraie** simulation du projet
  (`MoteurSimulation`).
- **En option :** la case *Prairie et forêt autour* pose le diorama dans l'herbe, avec des arbres, une mare et une
  forêt au loin. Sinon, il est sur une table, éclairé comme dans un atelier.

Le rendu 3D lui-même n'écrit que dans ce dossier. Les changements dans `model/` et `simulation/` sont ceux
demandés : la liste des fourmis est rangée dans `Racine`, l'acide ne descend plus sous 0, et le marécage
(`model/marecage.py`) est une vraie zone du modèle.

## Lancer

**Dans Blender :**

1. Onglet *Scripting* → *Ouvrir* `rendu_3d/blender_fourmiliere.py` → *Exécuter* (Alt+P).
2. Un onglet **Fourmilière** apparaît dans la barre latérale de la vue 3D (touche **N**).
3. Clique sur **Générer depuis le JSON**.

**En ligne de commande** (ouvre Blender et génère tout de suite) :

```
blender --python rendu_3d/blender_fourmiliere.py -- --generer
```

Une scène déjà générée est enregistrée dans `rendu_3d/fourmiliere.blend`. Ce fichier est ignoré par git, car il est lourd.
Après l'avoir ouverte, exécute quand même `blender_fourmiliere.py` (Alt+P) pour retrouver le panneau.

Le fichier lu est `rendu_3d/graphe_blender.json` s'il existe, sinon `data/graphe_grand.json`.
On peut en choisir un autre dans le champ *Fichier* du panneau.

Si le code du projet a une erreur, le diorama est quand même construit. Le message d'erreur s'affiche en bas du
panneau :

- **Le code ne se charge pas** (par exemple une faute de frappe) : le diorama n'a pas de fourmis.
- **L'erreur arrive pendant la simulation** : l'animation s'arrête à ce moment-là.

## Est-ce que c'est vraiment la simulation ?

Oui. Au clic sur **Générer**, `enregistrement.py` crée le graphe et le `MoteurSimulation` du projet, puis le fait
avancer image par image. Il note où est chaque fourmi, ce qu'elle porte, l'acide, les phéromones et la nourriture.
L'animation 3D rejoue exactement ces données.

Pour le voir à l'écran :

- **Les chiffres du moteur** s'affichent en haut de la vue 3D et sur les images rendues :
  - le temps simulé ;
  - les fourmis vivantes par type ;
  - les graines transportées ;
  - la nourriture restante ;
  - le nombre de salles et de tunnels touchés par l'acide.

  Deux cases du panneau permettent de les cacher.
- **Les traces de phéromones** brillent au fond des chemins :
  - **doré** : le chemin vers la nourriture ;
  - **bleu** : les fourmis qui explorent.

  Plus il y a de phéromones, plus la trace est vive. Elle s'efface quand elles s'évaporent.
- **L'acide** est un nuage vert posé au fond des salles et des chemins, avec une lueur verte. Il ne tombe pas au
  hasard. Il tombe :
  - sur les salles que tu as choisies ;
  - sur les salles vides **les plus loin des nids** (en nombre de tunnels), autant que le réglage *Acide loin des nids*.

  Ensuite, c'est le moteur qui le fait se propager. Les pompiers l'éteignent jusqu'à 0, exactement.

### Mode en direct

Dans la section **Simulation**, le bouton **Lancer la simulation en direct** fait tourner le moteur dans Blender en
temps réel, comme la fenêtre tkinter :

- les fourmis bougent à l'écran au fur et à mesure que le moteur avance ;
- **Échap** (ou le même bouton) arrête le direct et remet l'animation enregistrée.

### Verser de l'acide où on veut

1. Clique sur une salle. Plusieurs façons de la choisir :
   - le **cercle de son repère** (collection *Graphe (repères)*) ;
   - le **trou** ou la **reine** d'un nid ;
   - un **tas de graines**.

   Maj+clic pour en choisir plusieurs.
2. Section **Acide** → **Verser de l'acide sur la sélection**.
   - **En direct**, l'acide tombe tout de suite.
   - **Sinon**, les salles sont retenues (le panneau affiche leur nombre). L'acide y tombera après 3 s à la prochaine
     génération. La croix oublie ce choix.

## Ce qui est proportionnel au graphe

| Dans le JSON | Dans la 3D |
|---|---|
| `x`, `y` d'un nœud | position (1 pixel = 1 cm) |
| `capacite_max` | taille du creux de la salle (rayon ∝ √capacité, nid un peu plus grand) |
| `largeur` d'une arête | largeur du chemin creusé |
| `longueur` d'une arête | longueur réelle du chemin : s'il est plus long que la distance entre les salles, il serpente |
| `double_sens: false` | petites flèches claires au fond du chemin, qui montrent le sens |
| `type_salle` | nid (trou d'entrée, reine, œufs, drapeau de l'équipe), nourriture (tas de graines), vide |
| `quantite` (nourriture) | taille du tas de graines, qui diminue quand les fourmis en prennent |
| `taux_acide` pendant la simulation | densité du nuage vert dans la salle ou le chemin, plus une lueur verte |
| phéromones d'une arête | trace dorée ou bleue au fond du chemin |
| `zones` avec `type_zone: "MARECAGE"` | une mare sur ses salles (`noeuds`) et les tunnels entre elles |
| remplissage du marécage pendant la simulation | couleur de l'eau (bleu → olive → brun-rouge) |

Un marécage s'écrit dans la liste `"zones"` du JSON, à côté de `"noeuds"` et `"aretes"` :

```json
"zones": [
  {
    "id": "00000000-0000-0000-0000-000000002001",
    "type_zone": "MARECAGE",
    "nom": "Marécage",
    "capacite_max": 8,
    "noeuds": ["<id d'une salle>", "<id d'une autre salle>"]
  }
]
```

`capacite_max` est le nombre de fourmis accepté dans tout le marécage, les deux équipes ensemble.

La taille du diorama suit aussi le graphe : il y a toujours la même bande de sable entre les salles et le bord.

## Modifier le plateau à la main

### Depuis l'éditeur tkinter

```
python rendu_3d/editeur_tk.py
```

C'est l'interface habituelle, avec un bouton **Exporter pour Blender** en plus.
Il écrit `rendu_3d/graphe_blender.json`. Dans Blender, il suffit ensuite de cliquer sur **Générer depuis le JSON**.

### Directement dans Blender

La collection **Graphe (repères)** contient un repère par salle (sphère) et par tunnel (croix).

- **Déplacer** une salle : bouger son repère (G).
- **Supprimer** une salle : supprimer son repère (X). Ses tunnels disparaissent avec elle.
- **Ajouter** une salle :
  - soit dupliquer un repère (Maj+D) ;
  - soit placer le curseur 3D, choisir le type (vide / nid / nourriture), puis utiliser le **+** du panneau.

  Une nouvelle salle sans tunnel est reliée automatiquement à ses 2 voisines les plus proches.
- **Changer** une salle ou un tunnel : propriétés personnalisées du repère (*Propriétés de l'objet → Propriétés personnalisées*), par exemple :
  - `capacite_max`, `type_salle` ou `quantite` pour une salle ;
  - `largeur`, `longueur` ou `double_sens` pour un tunnel.

  Quand `longueur_auto` est coché, la longueur est recalculée d'après la distance. Décoche-le pour garder ta longueur à toi.

Clique ensuite sur **Reconstruire depuis les repères**. Tout est recalculé :
- le sable creusé ;
- la taille du diorama et de son socle ;
- la place des rochers, des champignons, de l'herbe et des racines.

Le résultat reste donc propre même après beaucoup de changements.

Les marécages ne sont pas des repères : la reconstruction reprend ceux du dernier JSON généré. Une salle
supprimée sort aussi de son marécage.

**Enregistrer le graphe en JSON** écrit le résultat dans `rendu_3d/graphe_blender.json`, que l'éditeur tkinter sait rouvrir.

## Réglages du panneau

- **Exploratrices / Pompiers / Guerrières** : nombre de fourmis par nid.
- **Acide loin des nids** : nombre de salles vides éloignées des nids qui reçoivent de l'acide après 3 s.
- **Durée simulée** et **Accélération** :
  - la vidéo dure *durée ÷ accélération* secondes ;
  - avec *Images par seconde*, cela donne le nombre d'images.
  - En direct, l'accélération règle aussi la vitesse du moteur.
- **Graine** : change le hasard (décor, dunes du sable et choix des fourmis enregistrés).
- **Finesse du relief** : Brouillon (rapide), Normale ou Fine.
- **Prairie et forêt autour** : pose le diorama dans une prairie au lieu d'une table (plus lent).

## Caméras et rendu

| Caméra | Vue |
|---|---|
| `FM_Camera` | tout le diorama en biais, socle compris (caméra active) |
| `FM_Camera_dessus` | vue de dessus orthographique, comme l'interface 2D |
| `FM_Camera_proche` | gros plan sur un nid |
| `FM_Camera_arche` | au ras du sable, devant une grande arche, avec un fond flou |
| `FM_Camera_suivi` | suit une exploratrice, à hauteur de fourmi |
| `FM_Camera_univers` | seulement avec la prairie : le diorama dans l'herbe, les arbres, la forêt au loin |

Pour changer de caméra : clic droit sur la caméra → *Définir comme caméra active* (Ctrl+Num0).

- **F12** : rendre l'image courante.
- **Ctrl+F12** : rendre toute l'animation. Choisis d'abord un dossier de sortie dans *Propriétés de sortie*.
- Les chiffres de la simulation sont écrits en haut de chaque image rendue.

## Les fichiers

| Fichier | Rôle |
|---|---|
| `blender_fourmiliere.py` | point d'entrée Blender, panneau, chiffres à l'écran, lecture des repères |
| `geometrie.py` | disposition des salles et des chemins, relief du sable creusé, sol de la prairie (numpy, sans Blender) |
| `enregistrement.py` | fait tourner `MoteurSimulation` et note chaque image (sans Blender) |
| `direct.py` | le mode en direct : le moteur tourne dans Blender et la 3D le suit |
| `construction.py` | bloc de sable, socle, nids, nourriture, flèches, repères, lumière, caméras |
| `decor.py` | le décor du diorama : rochers et cailloux moussus, champignons, herbe, racines en arche |
| `merveilles.py` | les grandes arches, les champignons lumineux, les lucioles et la rosée |
| `details.py` | les petits détails : feuilles mortes, fleurs, trèfles, glands, coccinelles, escargots… |
| `fourmis_debout.py` | les fourmis debout (pompier, guerrière, exploratrice) et leur marche |
| `marecage_3d.py` | le marécage : l'eau qui change de couleur, les roseaux, les massettes et les nénuphars |
| `nature.py` | la prairie facultative : herbe, fleurs, arbres, mare, forêt lointaine, papillons |
| `animation.py` | fourmis, nuages d'acide, traces de phéromones, tas de nourriture |
| `materiaux.py` | matériaux (sable, bois, mousse, racine vernie, fourmis, acide…), lumière d'atelier et ciel |
| `outils_blender.py` | petites fonctions communes |
| `sauvegarde.py` | graphe → JSON (même format que `data/`) |
| `editeur_tk.py` | interface tkinter + bouton d'export |

Comme la 3D lance le vrai moteur du projet, toute modification de `model/` ou `simulation/`
(vitesse des fourmis, propagation de l'acide…) se voit au prochain clic sur **Générer** ou en direct.
