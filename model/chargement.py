"""Construit un graphe à partir d'un fichier JSON."""

import json
from pathlib import Path
from uuid import UUID

from model.arete import Arete
from model.enums import Statut
from model.graph import Graph
from model.marecage import Marecage
from model.nid import Nid
from model.noeud import Noeud
from model.nourriture import Nourriture


def charger_json(chemin):
    """Renvoie le graphe et un dictionnaire {noeud: (x, y)} pour le dessin."""
    with open(chemin, encoding="utf-8") as fichier:
        donnees = json.load(fichier)

    graph = Graph()
    positions = {}
    noeuds_par_id = {}  # permet aux arêtes de retrouver leurs deux noeuds

    # Les noeuds viennent en premier, car chaque arête a besoin des siens
    for d in donnees["noeuds"]:
        noeud = _lire_noeud(d)
        graph.ajouter_noeud(noeud)
        if isinstance(noeud, Nid):
            graph.ajouter_nid(noeud)

        noeuds_par_id[d["id"]] = noeud
        positions[noeud] = (d["x"], d["y"])

    for d in donnees["aretes"]:
        graph.ajouter_arete(_lire_arete(d, noeuds_par_id))

    # Les zones viennent en dernier : elles ont besoin des noeuds et des arêtes.
    # get() renvoie [] si le fichier n'a pas de zones (les anciens fichiers).
    for d in donnees.get("zones", []):
        graph.ajouter_zone(_lire_zone(d, noeuds_par_id))

    # La portée maximale d'attaque des guerrières, en arêtes depuis un nid ennemi
    portee = donnees.get("portee_attaque", graph.portee_attaque)
    if not isinstance(portee, int) or portee < 1:
        raise ValueError(f"portee_attaque doit être un entier au moins égal à 1 : {portee!r}")
    graph.portee_attaque = portee

    return graph, positions


# Les effectifs proposés quand le fichier ne donne pas de "preset"
PRESET_PAR_DEFAUT = {"exploratrices": 10, "pompiers": 2, "guerrieres": 1, "voleuses": 1}


def infos_carte(chemin):
    """Lit la présentation d'une carte, sans construire le graphe.

    Un fichier peut avoir en plus "nom", "description", "preset" (les
    effectifs conseillés pour chaque type de fourmi, par nid) et
    "portee_attaque" (à combien d'arêtes d'un nid ennemi une guerrière attaque).
    """
    with open(chemin, encoding="utf-8") as fichier:
        donnees = json.load(fichier)
    noeuds = donnees["noeuds"]
    return {
        "chemin": Path(chemin),
        "nom": donnees.get("nom", Path(chemin).stem),
        "description": donnees.get("description", ""),
        "preset": {**PRESET_PAR_DEFAUT, **donnees.get("preset", {})},
        "noeuds": len(noeuds),
        "aretes": len(donnees["aretes"]),
        "equipes": sum(1 for n in noeuds if n["type_salle"] == "NID"),
        "marecages": len(donnees.get("zones", [])),
        "nourriture": sum(n.get("quantite", 0) for n in noeuds if n["type_salle"] == "NOURRITURE"),
        "donnees": donnees,  # pour dessiner la miniature
    }


def _caracteristiques_communes(d):
    """Lit les valeurs que les noeuds et les arêtes ont en commun."""
    return {
        "taux_acide": d["taux_acide"],
        "accessibilite": d["accessibilite"],
        "capacite_max": d["capacite_max"],
        "taux_occupation": d["taux_occupation"],
        "statut": Statut[d["statut"]],  # le texte "LIBRE" devient Statut.LIBRE
        "identifiant": UUID(d["id"]),  # le texte devient un objet UUID
    }


def _lire_noeud(d):
    """Crée le bon objet selon le type de salle : nid, nourriture ou salle vide."""
    options = _caracteristiques_communes(d)
    options["capteur_acide"] = d["capteur_acide"]

    # "**options" donne chaque entrée du dictionnaire comme un argument nommé
    if d["type_salle"] == "NID":
        return Nid(d["nom_equipe"], **options)
    if d["type_salle"] == "NOURRITURE":
        return Nourriture(d["quantite"], **options)
    if d["type_salle"] == "VIDE":
        return Noeud(**options)
    raise ValueError(f"Type de salle inconnu : {d['type_salle']}")


def _lire_zone(d, noeuds_par_id):
    if d["type_zone"] == "MARECAGE":
        noeuds = [noeuds_par_id[i] for i in d["noeuds"]]
        return Marecage(noeuds, d["capacite_max"], d.get("nom", "Marécage"), UUID(d["id"]))
    raise ValueError(f"Type de zone inconnu : {d['type_zone']}")


def _lire_arete(d, noeuds_par_id):
    return Arete(
        noeuds_par_id[d["depart"]],
        noeuds_par_id[d["arrive"]],
        largeur=d["largeur"],
        longueur=d["longueur"],
        # Si le fichier ne dit rien, l'arête est à double sens
        double_sens=d.get("double_sens", True),
        **_caracteristiques_communes(d),
    )
