"""Fait tourner la simulation du projet sans fenêtre et note chaque image.

Ce module utilise directement model/ et simulation/ : c'est le vrai
MoteurSimulation du projet qui décide de tout (déplacements, phéromones,
nourriture, acide, pompiers, guerrières). Quand le moteur ou les fourmis
changent dans le projet, l'animation 3D suit toute seule.

Il ne dépend ni de Blender ni de numpy, on peut donc le tester avec le Python
habituel :

    python -c "from rendu_3d.enregistrement import enregistrer; print(enregistrer('data/graphe_grand.json')['resume'])"
"""

import random
import traceback
from collections import deque

from model.arete import Arete
from model.chargement import charger_json
from model.enums import GameState
from simulation.moteur_simulation import MoteurSimulation

try:
    from model.enums import TypePheromone
except ImportError:  # une ancienne version du projet, sans phéromones
    TypePheromone = None


def _nom_type(fourmi):
    type_fourmi = getattr(fourmi, "type_fourmi", None)
    return getattr(type_fourmi, "name", type(fourmi).__name__.upper())


def creer_moteur(graph, effectifs):
    exploratrices, pompiers, guerrieres = effectifs
    try:
        return MoteurSimulation(
            graph,
            GameState.MENU,
            fourmis_par_nid=exploratrices,
            pompiers_par_nid=pompiers,
            guerrieres_par_nid=guerrieres,
        )
    except TypeError:
        # Le moteur a peut-être changé de paramètres : on garde ses valeurs
        return MoteurSimulation(graph, GameState.MENU)


def choisir_sources(graph, nombre, imposees=()):
    """Les salles où l'acide apparaît, sans hasard.

    D'abord les salles choisies à la main (imposees, des identifiants), puis
    les salles vides les plus éloignées des nids (en nombre de tunnels).
    """
    par_id = {str(n.id): n for n in graph.noeuds}
    sources = [par_id[i] for i in imposees if i in par_id]
    if nombre <= 0:
        return sources

    # Parcours en largeur depuis tous les nids : distance en nombre de tunnels
    distance = {nid: 0 for nid in graph.nids}
    file = deque(graph.nids)
    while file:
        noeud = file.popleft()
        for voisin in graph.voisins(noeud):
            if voisin not in distance:
                distance[voisin] = distance[noeud] + 1
                file.append(voisin)
    candidates = sorted(
        (n for n in graph.noeuds if n.type_salle.name == "VIDE" and n not in sources),
        key=lambda n: (-distance.get(n, 0), str(n.id)),
    )
    choisies = []
    for noeud in candidates:
        if len(choisies) >= nombre:
            break
        # Deux sources ne sont jamais voisines : l'acide part de plusieurs endroits
        if any(noeud in graph.voisins(autre) for autre in choisies):
            continue
        choisies.append(noeud)
    return sources + choisies


def pheromones(arete):
    """(phéromone de nourriture, phéromone de déplacement) sur une arête."""
    if TypePheromone is None or not hasattr(arete, "quantite_totale"):
        return 0.0, 0.0
    return (float(arete.quantite_totale(TypePheromone.NOURRITURE)),
            float(arete.quantite_totale(TypePheromone.DEPLACEMENT)))


def statistiques(graph, temps, quantite_depart):
    """Ce qu'on affiche à l'écran pendant l'animation."""
    vivantes = [f for f in graph.fourmis if f.est_vivante]
    par_type = {}
    for fourmi in vivantes:
        nom = _nom_type(fourmi)
        par_type[nom] = par_type.get(nom, 0) + 1
    restante = sum(getattr(n, "quantite", 0) for n in graph.noeuds if hasattr(n, "quantite"))
    return {
        "t": round(temps, 2),
        "vivantes": len(vivantes),
        "par_type": par_type,
        "portent": sum(1 for f in vivantes if getattr(f, "a_nourriture", False)),
        "nourriture": round(float(restante), 1),
        "nourriture_depart": round(float(quantite_depart), 1),
        "salles_acides": sum(1 for n in graph.noeuds if n.taux_acide > 0),
        "tunnels_acides": sum(1 for a in graph.aretes if a.taux_acide > 0),
        "acide_max": round(max([lieu.taux_acide for lieu in graph.noeuds + graph.aretes] or [0.0]), 2),
        # [id, nom, fourmis dedans, maximum, taux de remplissage] pour chaque marécage
        "marecages": [[str(z.id), z.nom, z.nombre_fourmis(), z.capacite_max, round(z.taux_remplissage(), 3)]
                      for z in getattr(graph, "zones", [])],
    }


def etat_de(fourmi):
    """L'état d'une fourmi, tel que l'animation 3D le lit."""
    vivante = bool(fourmi.est_vivante)
    porte = bool(getattr(fourmi, "a_nourriture", False))
    if isinstance(fourmi.position, Arete):
        origine = fourmi.noeud_origine or fourmi.position.depart
        return ["A", str(fourmi.position.id), str(origine.id),
                round(float(fourmi.progression), 4), vivante, porte]
    attend = getattr(fourmi, "attente", 0) > 0
    return ["N", str(fourmi.position.id), attend, vivante, porte]


def enregistrer(
    chemin_json,
    duree=120.0,
    images_par_seconde=24,
    vitesse=4.0,
    effectifs=(8, 1, 2),
    sources_acide=2,
    moment_acide=3.0,
    graine=7,
    sources_imposees=(),
):
    """Renvoie un dictionnaire qui décrit chaque image de la simulation.

    duree : secondes de simulation ; vitesse : secondes de simulation par
    seconde de vidéo ; effectifs : (exploratrices, pompiers, guerrières) par nid ;
    sources_acide : salles éloignées des nids où l'on verse de l'acide ;
    sources_imposees : identifiants de salles choisies à la main.
    """
    random.seed(graine)  # les fourmis tirent leurs choix avec le module random
    graph, _positions = charger_json(chemin_json)
    moteur = creer_moteur(graph, effectifs)
    moteur.start_sim()

    sources = choisir_sources(graph, sources_acide, sources_imposees)
    pas = vitesse / images_par_seconde  # secondes de simulation entre deux images
    nombre_images = max(2, int(round(duree / pas)))
    quantite_depart = sum(getattr(n, "quantite", 0) for n in graph.noeuds if hasattr(n, "quantite"))

    acide_noeuds = {str(n.id): [] for n in graph.noeuds}
    acide_aretes = {str(a.id): [] for a in graph.aretes}
    nourriture = {str(n.id): [] for n in graph.noeuds if hasattr(n, "quantite")}
    odeurs = {str(a.id): ([], []) for a in graph.aretes}
    stats = []
    fourmis = {}  # {fourmi: {"type", "equipe", "etats"}}
    erreur = None

    def noter(image, temps):
        for noeud in graph.noeuds:
            acide_noeuds[str(noeud.id)].append(round(float(noeud.taux_acide), 4))
            if hasattr(noeud, "quantite"):
                nourriture[str(noeud.id)].append(float(noeud.quantite))
        for arete in graph.aretes:
            acide_aretes[str(arete.id)].append(round(float(arete.taux_acide), 4))
            vers_nourriture, deplacement = pheromones(arete)
            odeurs[str(arete.id)][0].append(round(vers_nourriture, 3))
            odeurs[str(arete.id)][1].append(round(deplacement, 3))
        stats.append(statistiques(graph, temps, quantite_depart))

        for fourmi in graph.fourmis:
            if fourmi not in fourmis:
                fourmis[fourmi] = {
                    "type": _nom_type(fourmi),
                    "equipe": str(fourmi.nid.id),
                    "etats": [None] * image,  # absente avant sa naissance
                }
            fourmis[fourmi]["etats"].append(etat_de(fourmi))

        for infos in fourmis.values():
            if len(infos["etats"]) <= image:
                infos["etats"].append(None)  # retirée du graphe

    temps = 0.0
    acide_pose = False
    noter(0, temps)
    for image in range(1, nombre_images):
        try:
            if not acide_pose and temps >= moment_acide:
                for source in sources:
                    graph.poser_acide(source)
                acide_pose = True
            moteur.tick(pas)
            temps += pas
        except Exception:  # le code du projet est en cours d'écriture
            erreur = traceback.format_exc(limit=3)
            nombre_images = image
            break
        noter(image, temps)

    garder = lambda valeurs: max(valeurs, default=0) > 0  # noqa: E731
    return {
        "images_par_seconde": images_par_seconde,
        "vitesse": vitesse,
        "nombre_images": nombre_images,
        "acide_noeuds": {k: v for k, v in acide_noeuds.items() if garder(v)},
        "acide_aretes": {k: v for k, v in acide_aretes.items() if garder(v)},
        "nourriture": nourriture,
        "pheromones": {k: v for k, v in odeurs.items() if garder(v[0]) or garder(v[1])},
        "stats": stats[:nombre_images],
        "fourmis": list(fourmis.values()),
        "sources": [str(s.id) for s in sources],
        "erreur": erreur,
        "resume": (
            f"{nombre_images} images, {len(fourmis)} fourmis, "
            f"{sum(garder(v) for v in acide_noeuds.values())} salles et "
            f"{sum(garder(v) for v in acide_aretes.values())} tunnels touchés par l'acide"
            + (" (simulation arrêtée par une erreur)" if erreur else "")
        ),
    }
