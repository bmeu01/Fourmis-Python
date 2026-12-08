"""Écrit un graphe du projet dans un fichier JSON lisible par model/chargement.py.

Ce module n'utilise ni Blender ni tkinter : l'éditeur tkinter et Blender s'en
servent tous les deux.
"""

import json

from model.nid import Nid
from model.nourriture import Nourriture


def _communs(element):
    return {
        "id": str(element.id),
        "taux_acide": element.taux_acide,
        "accessibilite": element.accessibilite,
        "capacite_max": element.capacite_max,
        "taux_occupation": element.taux_occupation,
        "statut": element.statut.name,
    }


def graphe_vers_dict(graph, positions):
    """Renvoie un dictionnaire au même format que data/graphe_grand.json."""
    noeuds = []
    for noeud in graph.noeuds:
        x, y = positions[noeud]
        d = _communs(noeud)
        d["type_salle"] = noeud.type_salle.name
        d["x"] = round(float(x), 2)
        d["y"] = round(float(y), 2)
        d["capteur_acide"] = noeud.capteur_acide
        if isinstance(noeud, Nid):
            d["nom_equipe"] = noeud.nom_equipe
        if isinstance(noeud, Nourriture):
            d["quantite"] = getattr(noeud, "quantite_initiale", noeud.quantite)
        noeuds.append(d)

    aretes = []
    for arete in graph.aretes:
        d = _communs(arete)
        d["depart"] = str(arete.depart.id)
        d["arrive"] = str(arete.arrive.id)
        d["double_sens"] = arete.double_sens
        d["largeur"] = arete.largeur
        d["longueur"] = round(float(arete.longueur), 3)
        aretes.append(d)

    zones = []
    for zone in getattr(graph, "zones", []):
        zones.append({
            "id": str(zone.id),
            "type_zone": "MARECAGE",
            "nom": zone.nom,
            "capacite_max": zone.capacite_max,
            "noeuds": [str(n.id) for n in zone.liste_noeuds if n in graph.noeuds],
        })

    return {"portee_attaque": graph.portee_attaque, "noeuds": noeuds, "aretes": aretes, "zones": zones}


def ecrire_json(donnees, chemin):
    with open(chemin, "w", encoding="utf-8") as fichier:
        json.dump(donnees, fichier, indent=2, ensure_ascii=False)
