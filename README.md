# Une fourmilière simulée en Python

Ce projet dessine une fourmilière et fait marcher des fourmis dedans.
L'affichage utilise `pygame-ce`, plus fluide et plus joli que `tkinter`. Une
**vue 3D** (Panda3D) peut s'ouvrir en plus, dans une deuxième fenêtre.

## Installer puis lancer

```bash
python -m pip install -r requirements.txt
python main.py
```

`requirements.txt` installe aussi Panda3D, panda3d-simplepbr et numpy, pour la vue 3D.
Elle est facultative : sans eux, tout le reste marche et la case de la vue 3D est grisée.

Pour ouvrir la vue 3D dès le départ (sinon, cochez la case de l'accueil) :

```bash
python main.py --3d
```

L'ancienne fenêtre `tkinter` existe toujours, sans rien à installer :

```bash
python main.py --tk
```

`python main.py` ouvre toujours la fenêtre pygame. Si le Python utilisé n'a pas
`pygame-ce` (par exemple celui de MSYS2 qu'utilisent certains éditeurs), le
programme se relance tout seul avec un autre Python de l'ordinateur qui l'a. S'il
n'en trouve aucun, il affiche la commande d'installation.

Sous Linux, utilisez au besoin:
```
/usr/bin/python3 main.py
```

`python main.py` ouvre d'abord l'**écran d'accueil** : chaque fichier JSON du dossier
`data` y est une carte, avec sa miniature, sa description et ses effectifs conseillés.
Cliquez sur une carte (ou tapez son numéro) pour la charger. Le bouton **Cartes** du
panneau ramène à l'accueil.

| Carte | Fichier | Ce qu'elle a |
|---|---|---|
| Les trois royaumes | `graphe_trois_royaumes.json` | 161 salles, 3 équipes, un grand marais de 17 îles au sud et deux petits marécages, un quadrillage 7 × 7 autour du grand grenier |
| Le grand terrain | `graphe_grand.json` | 57 salles, 2 équipes, 1 marécage |
| Petit exemple | `graphe_exemple.json` | 4 salles, 1 équipe |

Pour sauter l'accueil et ouvrir directement un fichier :

```bash
python main.py data/graphe_exemple.json
```

Un fichier de carte peut avoir, en plus des noeuds, arêtes et zones :

```json
"nom": "Les trois royaumes",
"description": "Une phrase affichée sous la miniature.",
"preset": {"exploratrices": 25, "pompiers": 2, "guerrieres": 4, "voleuses": 2}
```

## Utiliser

1. Choisissez **Salle**, **Nid** ou **Nourriture** puis cliquez dans le vide.
2. Choisissez **Arête** puis cliquez sur le départ et sur l'arrivée.
3. Réglez le nombre de fourmis de chaque type par nid, de 0 à 200. Le preset de la
   carte est déjà rempli. Restez appuyé sur **-** ou **+** pour faire défiler (de
   plus en plus vite), Maj + clic va de 10 en 10, la molette marche aussi. Cliquez
   sur le nombre pour l'écrire au clavier, puis Entrée.
4. Cliquez sur **Lancer la simulation**.
5. Réglez la **Vitesse** de 0 à 20. **Pause** arrête le temps.
6. **Un pas** met en pause puis avance la simulation de 0,5 seconde à chaque clic.

| Commande | Effet |
|---|---|
| clic droit (ou molette enfoncée) + glisser, flèches | déplacer la carte |
| molette sur la carte | zoomer autour de la souris |
| F | voir tout le terrain |
| D | ouvrir / fermer la vue 3D |
| Espace | pause / reprendre |
| N | un pas |
| Entrée | lancer / arrêter |
| B | revoir le bilan de la dernière partie |
| S | ouvrir / fermer les statistiques des chemins |
| V | cacher les chemins dessinés sur la carte |
| 1 à 5 | mettre une équipe en avant (ou l'enlever) |
| L | montrer ou cacher la légende des couleurs |
| 0 | toutes les équipes nettes |
| A | poser de l'acide |
| C | laisser la dernière équipe continuer seule |
| + / - | vitesse : pause, x0,25, x0,5, x0,75, puis x1 à x20 |
| Échap | annuler la galerie en cours ou le mode acide |

La case **Double sens** est cochée au départ. Décochez la pour créer une arête à
sens unique. Une flèche montre alors le sens.

Dans un fichier JSON une arête est à double sens. Ajoutez `"double_sens": false`
pour la limiter au sens du départ vers l'arrivée.

La simulation demande au moins un nid et une nourriture. Pour modifier le graphe
pendant qu'elle tourne, cliquez d'abord sur **Arrêter Simulation**.

## La vue 3D

Cochez **Ouvrir aussi la vue 3D (Panda3D)** sous les cartes de l'accueil (ou tapez
D). Une deuxième fenêtre s'ouvre avec la même partie en 3D, dans le style du
diorama Blender (`rendu_3d/`) : sable orangé tacheté posé dans une boîte en bois,
galeries creusées avec leurs rebords, rochers moussus, cailloux, touffes d'herbe,
champignons crème à pois roses et champignons corail, racines vernies en arche,
nids (trou, oeufs, drapeau), marécages avec roseaux et nénuphars, tas de graines
qui diminuent et fourmis brillantes animées.

Ce que la 3D montre en plus de la 2D :

- les **phéromones** sont des traînées de brume, turquoise (déplacement) ou violette
  (nourriture), avec un filet lumineux au milieu ; une vague de lumière court le long
  de la traînée, et plus il y a de phéromone, plus la brume est large et dense ;
- l'**acide** est un nuage vert qui grossit et fonce quand le taux monte. Dans une
  galerie, il avance depuis la salle d'où il vient et la remplit au moment où il
  devient assez fort pour gagner la salle d'en face ;
- une fourmi **intoxiquée** verdit, titube, s'entoure d'un halo vert et laisse monter
  des bulles ;
- les **voleuses** sont tout en noir et cagoulées, avec un pied-de-biche rouge dans le
  dos ; leur foulard, la fente de la cagoule et leur sac de butin sont aux couleurs de
  l'équipe ;
- les **guerrières** portent un treillis camouflé, un casque militaire avec une bande
  aux couleurs de l'équipe et des grenades sur le dos : celle du milieu est l'acide,
  vert vif tant qu'elle en a ;
- il n'y a pas de passerelles dans les marécages : les fourmis y nagent, à moitié
  dans l'eau. (La 2D garde ses pontons.)
- une fourmi **bloquée** porte un panneau « ! » jaune au-dessus de la tête, comme
  en 2D.

**Suivre une fourmi** : dans la fenêtre 3D, tapez 1 à 5 pour suivre une fourmi en
vie de cette équipe, prise au hasard. La caméra se place derrière elle et la suit
en douceur ; la molette règle la distance. V passe à la vue de ses yeux (juste
au-dessus de sa tête). Retapez le même chiffre pour une autre fourmi. En haut, une
ligne dit qui on suit et son état (bloquée, chargée, intoxiquée). Si elle meurt, la
caméra passe à une autre fourmi de l'équipe. Échap, F, les flèches ou le clic droit
arrêtent le suivi.

Le relief vient du même code que la version Blender (`rendu_3d/geometrie.py`). Le
rendu utilise simplepbr : matériaux physiques, ombres douces du soleil et tonemap
filmique. La construction prend quelques secondes sur les grandes cartes, puis la
vue tourne autour de 50 images par seconde avec la fenêtre 2D.

La fenêtre 3D ne calcule rien : à chaque image, la fenêtre pygame fait avancer la
simulation, puis la 3D relit le même graphe et les mêmes fourmis. Tout ce qui se
fait dans la fenêtre 2D (vitesse, pause, acide, mise en avant d'une équipe,
nouvelles salles) se voit donc aussitôt en 3D.

| Commande dans la fenêtre 3D | Effet |
|---|---|
| clic gauche + glisser | tourner autour du terrain |
| clic droit + glisser, flèches | se déplacer |
| molette | zoomer |
| F | tout voir |
| 1 à 5 | suivre une fourmi au hasard de cette équipe (encore : une autre) |
| V | derrière la fourmi suivie, ou à travers ses yeux |
| Échap | arrêter de suivre |
| L | montrer ou cacher la légende |

La caméra ne saute jamais : tourner, zoomer, se déplacer, tout voir, commencer ou
arrêter un suivi, tout glisse. Elle est tirée vers sa place par un ressort amorti
(classe `Ressort` dans `ui_3d/vue.py`) : elle démarre et s'arrête en douceur, sans
dépasser, et le mouvement est le même à 30 ou à 60 images par seconde. En suivi, la
caméra rattrape vite la fourmi mais ne se remet que lentement dans son dos : un
demi-tour de la fourmi devient un lent virage de la caméra.

Fermer la fenêtre 3D (sa croix, ou D dans la fenêtre 2D) ne touche pas à la
partie. Le choix est gardé quand on change de carte.

## Les phéromones

Seules les **exploratrices** posent et lisent des phéromones. Les autres fourmis
(pompiers, guerrières, voleuses) prennent leur chemin avec Dijkstra.

Chaque fois qu'une exploratrice s'engage dans un tunnel, elle y pose une odeur.
Le type d'odeur dit ce qu'elle faisait :

| Type | Couleur | Posée par une exploratrice qui | Suivie par une exploratrice qui |
|---|---|---|---|
| Déplacement | turquoise | cherche de la nourriture (« je cherche ») | rapporte de la nourriture sans retrouver son chemin |
| Nourriture | violet | rapporte de la nourriture (« j'en rapporte ») | cherche de la nourriture |

Une fourmi vide suit donc l'odeur violette : elle mène à la nourriture, puisque
des fourmis chargées en sont revenues par là. Une fourmi chargée remonte d'abord
son propre chemin jusqu'au nid (elle le retient en oubliant ses boucles). Si ce
n'est plus possible, elle suit l'odeur turquoise, qui mène au nid.

À chaque salle, l'exploratrice prend le tunnel où l'odeur qu'elle cherche est la
plus forte (sans faire demi-tour, sauf dans un cul-de-sac). Une fois sur dix, elle
choisit au hasard : c'est ainsi qu'elle découvre de nouveaux chemins. Chaque
équipe ne sent que ses propres odeurs.

Une odeur perd la moitié de sa force en 10 secondes et disparaît sous 0,05. Un
chemin que plus personne ne prend s'efface donc tout seul, et le chemin le plus
emprunté, souvent le plus court, devient le plus fort. Dans un marécage, les
fourmis marchent au hasard sans poser d'odeur.

En 2D, chaque tunnel a deux traits : turquoise d'un côté, violet de l'autre, plus
épais quand l'odeur est forte. En 3D, ce sont des traînées de brume de la même
couleur, plus larges et plus denses quand l'odeur est forte.

**Légende** : L (ou un clic sur l'encadré) montre ou cache la légende des
couleurs, en bas à droite de la carte 2D et en haut à droite de la fenêtre 3D.

## Les équipes

Chaque nid forme une équipe avec sa couleur. Ajoutez un nid pour ajouter une
équipe. Les équipes partagent la nourriture mais pas leurs phéromones. Une fourmi
rapporte et mange seulement dans son propre nid.

## Les types de fourmis

| Type | Poids | Son allure | Ce qu'elle fait |
|---|---|---|---|
| Exploratrice | 1 | fine, abdomen rayé, longues antennes à bouts dorés | cherche la nourriture et la rapporte à la réserve du nid |
| Voleuse | 1,5 | tenue sombre, masque de bandit, sac de butin sur le dos | vole la réserve des nids ennemis par le chemin le moins encombré |
| Guerrière | 2 | grosse tête, mandibules en faucille, épines, glande à acide verte | pose de l'acide près des nids ennemis |
| Pompier | 3 | casque jaune, réservoir d'eau bleu et tuyau | éteint l'acide partout dans le graphe ; accourt au nid si le nid est touché |

Le corps prend la couleur de l'équipe. Une fourmi chargée tient une graine verte
(la voleuse la met dans son sac, qui gonfle). Une fourmi intoxiquée verdit et fait
des bulles ; une morte devient grise, pattes repliées.

Une fourmi **bloquée** a un « ! » jaune qui sautille au-dessus d'elle : elle ne
trouve aucun passage (tunnel plein, acide, fleurs, cadavre, sens unique) et attend.

Une **morte** reste 30 secondes sur place avant de disparaître. Son corps garde sa
place dans une salle, et dans un tunnel il **bloque le passage** : plus aucune
fourmi n'y entre tant qu'il est là. Les autres recalculent leur chemin à la salle
suivante et font le détour.

Chaque fourmi est dessinée un peu plus grosse quand son poids augmente : 15 % de
plus par unité de poids. Le poids compte aussi dans la place prise dans une salle.

Tant qu'elles n'ont pas d'attaque ou d'acide à traiter, les guerrières et les
pompiers patrouillent au hasard sans faire demi-tour. La glande de la guerrière
s'éteint après l'attaque.

**Alerte au nid** : dès qu'il y a de l'acide sur un nid, tous les pompiers de cette
équipe laissent le reste et y vont par le plus court chemin.

**Tout éteindre** : un pompier va vers l'acide le plus proche, où qu'il soit, et
l'éteint, même l'acide posé par une équipière. Sans acide, il patrouille.
Il ne meurt jamais de l'acide, seulement de faim.

Une guerrière attaque toutes les 5 à 20 secondes, si elle a assez d'énergie pour
traverser le terrain. Elle ne vise que les salles près d'un nid ennemi qu'elle peut
vraiment atteindre. Si aucune ne l'est (tunnels pleins, cadavres, fleurs), ou si
son chemin se ferme en route, elle n'insiste pas : elle patrouille et retente à
l'attaque suivante.

Sous chaque nid, **réserve** compte la nourriture rapportée. Les voleuses ennemies
y prennent une unité à la fois.

## La fin de la partie

1. Une équipe **perd** quand sa dernière exploratrice meurt : plus personne ne
   nourrit le nid. Son nom est barré dans le panneau.
2. Ses autres fourmis **abandonnent** et pâlissent. Elles errent au hasard, ne
   mangent plus et s'épuisent : elles meurent en moins de 30 secondes. Les
   guerrières n'attaquent plus, les voleuses ne volent plus, les pompiers
   n'éteignent plus et perdent leur casque, leur réservoir et leur protection.
3. Une équipe est **éliminée** quand sa dernière fourmi est morte.
4. La simulation **s'arrête** quand il ne reste **qu'une seule équipe** en vie.
5. Une fenêtre de **bilan** s'ouvre : durée, nourriture prise, lieux encore acides
   puis, pour chaque équipe classée, ses fourmis en vie sur nées, ses mortes
   (acide ou faim), sa nourriture (récoltée, volée, perdue, réserve), ses attaques
   et les salles éteintes par ses pompiers.

**Voir la carte** ferme le bilan sans rien effacer (B le rouvre). **Nouvelle
partie** remet le terrain comme avant le lancement. Arrêter la simulation à la
main montre aussi le bilan.

**Continuer avec …** (ou la touche C, ou le bouton Continuer du panneau) relance la
partie : la dernière équipe joue seule jusqu'à la mort de sa dernière fourmi, puis
un nouveau bilan s'ouvre. Seuls l'acide et la faim peuvent encore la tuer : elle
peut tenir longtemps, et **Arrêter** reste possible à tout moment. Sur une carte à
un seul nid, la partie va directement jusqu'à la mort de l'équipe.

Une équipe lancée sans exploratrice ne peut pas perdre.

## Les presets

Chaque carte propose des effectifs par nid, déjà remplis dans les compteurs. Ils
viennent de tests : environ 900 parties jouées sans affichage, en essayant toutes
les combinaisons d'une grille (exploratrices, pompiers, guerrières, voleuses),
puis les 8 meilleures de chaque carte rejouées 8 fois.

Une partie est jugée intéressante si elle se termine (une équipe éliminée), dure
une dizaine de minutes simulées, a des morts par l'acide, des attaques régulières,
des vols, récolte la nourriture et si les fourmis apprennent leurs chemins
(efficacité). Trop de fourmis enlève un peu de points : l'affichage ralentit.

| Carte | Exploratrices | Pompiers | Guerrières | Voleuses | Durée moyenne |
|---|---|---|---|---|---|
| Les trois royaumes | 25 | 4 | 8 | 4 | 19 min simulées, toujours finie |
| Le grand terrain | 25 | 2 | 8 | 4 | 9 min simulées, toujours finie |
| Petit exemple | 8 | 1 | 0 | 0 | ne finit pas : une seule équipe, nid tout proche |

Ce que les tests montrent :
- beaucoup de guerrières (6 à 8 par nid) : comme les pompiers éteignent tout,
  il faut beaucoup d'attaques pour que l'acide tue ;
- 2 pompiers suffisent sur deux équipes, 4 sur trois équipes (plus d'acide) ;
  avec 1 seul pompier, l'acide gagne trop vite ;
- 18 à 25 exploratrices : moins, la récolte est lente ; plus, la nourriture
  s'épuise vite et la partie finit trop tôt ;
- 2 à 4 voleuses rendent les réserves vivantes sans tout piller.

Soit environ 6 exploratrices pour 2 guerrières, 1 voleuse et ½ à 1 pompier.
Avec vitesse x5, une partie des trois royaumes dure environ 4 minutes.

## Mettre une équipe en avant

Cliquez sur une équipe dans la partie **ÉQUIPES** du panneau (ou tapez son
numéro). Sa case se coche et les fourmis et phéromones des autres équipes
deviennent presque transparentes. Cochez une deuxième équipe : elle devient nette
aussi, la première le reste. Décochez toutes les équipes : tout redevient net.

## Les statistiques des chemins

Le bouton **Statistiques** (ou S) répond à une question : **les fourmis
trouvent-elles le bon chemin ?** Tout est compté en **étapes** : une étape, c'est
un tunnel traversé. On compte les étapes de chaque exploratrice, du nid jusqu'à la
nourriture (détours compris), et on les compare au chemin qui en demande le moins.

Choisissez une équipe (onglets en haut), puis une source à gauche (clic ou ↑ ↓).
Chaque source montre son nombre d'allers, ses étapes en moyenne et une note
d'efficacité, du rouge (beaucoup de détours) au vert.

À droite, pour la source choisie :

| Partie | Ce qu'elle montre |
|---|---|
| Étapes des fourmis | moyenne des 20 derniers allers, détours compris |
| Le moins possible | le chemin avec le moins de tunnels (parcours en largeur) |
| Efficacité | le moins possible ÷ étapes des fourmis ; 100 % = aucune étape de trop |
| Allers mesurés | le nombre d'allers et le meilleur |
| La phrase | « une exploratrice fait 1,8 étape de trop par aller », en clair |
| Les barres | combien d'étapes pour chaque méthode : fourmis (avec et sans les boucles), piste de phéromones, moins d'étapes, plus court en distance (Dijkstra), arbre minimal (Kruskal), moins encombré |
| La courbe | les étapes de chaque aller, du premier au dernier, avec une moyenne sur 10 allers et le minimum en pointillés : on voit les fourmis apprendre |

Les longueurs restent écrites en petit à côté des barres. Les allers très longs
sont posés en haut de la courbe avec une flèche pour ne pas l'écraser.
**Voir sur la carte** dessine les chemins sur le terrain, avec leur légende.

Le quadrillage des « trois royaumes » est fait pour ça : beaucoup de chemins
de même longueur mènent au grand grenier, et les phéromones en choisissent un.
Kruskal y est souvent bien plus long que le plus court chemin : l'arbre minimal
relie toutes les salles au moindre coût, pas le nid à la nourriture.

## Les trois chemins

| Chemin | Qui | Coût d'un tunnel |
|---|---|---|
| Le plus court | pompiers, guerrières, retour au nid | longueur |
| Le moins encombré | voleuses | longueur × (1 + 3 × (occupation du tunnel + occupation de la salle)) |
| Accessible | guerrières | longueur, sans les salles et tunnels fleuris |

Pour les statistiques, un quatrième calcul compte chaque tunnel pour 1 : le chemin
avec le moins d'étapes (un parcours en largeur, fait par le même Dijkstra).

Les trois utilisent Dijkstra (`deplacementDijkstra` dans `model/fourmis.py`), en
O((N + A) log N). Le calcul est refait à chaque salle, donc un lieu qui se remplit
ou devient trop acide est évité tout de suite.

## Les zones fleuries

Une salle ou un tunnel avec `"accessibilite": "FLEURI"` est couvert de fleurs. Les
guerrières n'y entrent pas : elles piétineraient les fleurs. Les autres fourmis
y passent normalement. C'est l'équivalent du chemin PMR du sujet.

Les fleurs ne doivent jamais couper un nid du reste du terrain : chaque nid garde
un accès sans fleurs, sinon ses guerrières ne pourraient plus attaquer.

## Les marécages

Un marécage relie plusieurs camps. Toutes les équipes partagent sa capacité,
affichée au-dessus de lui (le grand marais du Sud des trois royaumes accepte 20
fourmis, les petits marécages 8). Dedans, les fourmis marchent au hasard, sans poser de phéromone, et
traversent les tunnels deux fois moins vite. L'acide n'y entre jamais.

## La nourriture et la faim

**Les sources.** Une source contient un nombre d'unités, écrit sous elle ; l'arc vert
autour d'elle montre ce qui reste (en 3D, son tas de graines fond). Une source vide
devient une salle normale.

**Le trajet d'une unité.**
1. Une exploratrice vide arrive à une source : elle prend une unité (une graine verte
   apparaît sur elle) et la source baisse d'une unité.
2. Elle rentre à son nid, en remontant son chemin ou en suivant l'odeur turquoise.
   Elle pose de l'odeur violette tout le long : les autres trouveront la source.
3. Au nid, l'unité rejoint la **réserve** de l'équipe (écrite sous le nid).
4. Les **voleuses** ennemies viennent prendre la réserve, une unité à la fois, et la
   rapportent dans leur propre réserve.

La réserve sert à compter qui récolte le mieux (et à être pillée). Elle ne nourrit
pas les fourmis : manger au nid est gratuit.

**La faim.** Une fourmi a 300 points d'énergie. Chaque tunnel lui coûte autant que
sa longueur, retirés quand elle s'y engage. Sous 90 points, elle a faim :
- à son nid, elle mange toujours et repart pleine ;
- à une source, elle mange une unité de la source ;
- ailleurs, si elle porte une graine, elle la mange (l'unité est perdue pour le nid).

À 0 ou moins, elle meurt de faim en arrivant dans la salle suivante, sauf si elle
peut y manger (son nid, une source, ou la graine qu'elle porte). Une fourmi dont
l'équipe a perdu ne mange plus et s'épuise en 30 secondes, où qu'elle soit.

## L'acide

Cliquez sur **Poser de l'acide** puis sur un noeud, avant ou pendant la simulation.
Toutes les 5 secondes de simulation, le taux monte. Au-delà de 60 %, l'acide
gagne les voisins. Il avance ainsi de noeud en noeud jusqu'à ce qu'un pompier
l'éteigne.

Une exploratrice n'entre plus là où le taux dépasse 70 %. En dessous, l'acide
l'intoxique peu à peu. Une fourmi intoxiquée vire au vert avec des bulles. Elle
meurt quand la dose est trop forte. Loin de l'acide, elle se remet lentement.
La guerrière résiste mieux et le pompier ne risque rien.

## Les fichiers

```
main.py                           ouvre la fenêtre
test_chargement.py                teste la lecture du JSON
data/graphe_trois_royaumes.json   la grande carte à trois équipes
data/graphe_grand.json            la carte à deux équipes
data/graphe_exemple.json          un petit graphe utilisé par le test
model/                            les noeuds, les arêtes et le graphe
model/fourmis.py                  ce que toutes les fourmis savent faire
model/exploratrice.py             la fourmi qui rapporte la nourriture
model/pompier.py                  la fourmi qui éteint l'acide
model/guerriere.py                la fourmi qui pose de l'acide
model/voleuse.py                  la fourmi qui vole les réserves ennemies
model/marecage.py                 la zone partagée au milieu du terrain
model/statistiques.py             les chiffres d'une équipe et les allers des exploratrices
simulation/moteur_simulation.py   fait avancer les fourmis et repère la fin de partie
simulation/bilan.py               le bilan de fin, classé par équipe
simulation/analyse_chemins.py     Dijkstra, Kruskal, piste de phéromones : les comparaisons
ui_pygame/lanceur.py              ouvre la fenêtre et enchaîne l'accueil et les cartes
ui_pygame/accueil.py              l'écran de choix de la carte
ui_pygame/application.py          la fenêtre d'une carte : panneau, carte, souris, clavier
ui_pygame/ecran_stats.py          l'écran de statistiques et le dessin des chemins
ui_pygame/legende.py              la légende des couleurs de la carte (touche L)
ui_pygame/sprites.py              le dessin des quatre styles de fourmis
ui_pygame/decor.py                galeries, salles, nids, fleurs, pontons
ui_pygame/effets.py               eau, phéromones, acide, nourriture, réserves
ui_pygame/widgets.py              boutons, compteurs et curseur
ui_pygame/fenetre_bilan.py        la fenêtre de bilan de fin
ui_3d/vue.py                      la fenêtre 3D (Panda3D) : lumière, caméra, fourmis, acide, phéromones
ui_3d/diorama.py                  le décor façon Blender : sable, boîte en bois, rochers, herbe, champignons...
ui_3d/maillages.py                maillages numpy envoyés à Panda3D (sphères, tubes, copies en série)
ui_3d/brume.py                    la brume (phéromones, acide, halos, bulles) : un petit shader GLSL
ui_3d/fourmis_3d.py               les quatre styles de fourmis en 3D et leurs 8 positions de pattes
ui_3d/formes.py                   sphère, cylindre, cône, boîte, disque, bande faits à la main
ui/                               l'ancienne fenêtre tkinter (python main.py --tk)
```

## Tester

```bash
python test_chargement.py
```

## Les limites

Les ajouts faits dans la fenêtre ne sont pas sauvegardés.
Une fourmi reste bloquée sur un noeud sans arête de sortie (elle affiche alors son « ! »).
