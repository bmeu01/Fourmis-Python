"""Construit un graphe à partir d'un fichier JSON."""

import json
from uuid import UUID

from model.arete import Arete
from model.enums import Statut
from model.graph import Graph
from model.nid import Nid
from model.noeud import Noeud
from model.nourriture import Nourriture


def charger_json(chemin):
    """Renvoie le graphe et un dictionnaire {noeud: (x, y)} pour le dessin."""
    # 0) Lire le fichier : on obtient des dictionnaires et des listes
    with open(chemin, encoding="utf-8") as fichier:
        donnees = json.load(fichier)

    graph = Graph()
    annuaire = {}  # texte de l'id -> objet noeud
    positions = {}  # objet noeud -> (x, y)

    # 1) Tous les noeuds d'abord
    for d in donnees["noeuds"]:
        # Les valeurs communes aux trois sortes de noeuds
        options = {
            "capteur_acide": d["capteur_acide"],
            "taux_acide": d["taux_acide"],
            "accessibilite": d["accessibilite"],
            "capacite_max": d["capacite_max"],
            "taux_occupation": d["taux_occupation"],
            "statut": Statut[d["statut"]],  # "LIBRE" -> Statut.LIBRE
            "identifiant": UUID(d["id"]),  # texte -> UUID
        }

        # "**options" donne chaque entrée du dictionnaire comme argument nommé
        if d["type_salle"] == "NID":
            noeud = Nid(d["nom_equipe"], **options)
            graph.ajouter_nid(noeud)
        elif d["type_salle"] == "NOURRITURE":
            noeud = Nourriture(d["quantite"], **options)
        elif d["type_salle"] == "VIDE":
            noeud = Noeud(**options)
        else:
            raise ValueError(f"Type de salle inconnu : {d['type_salle']}")

        graph.ajouter_noeud(noeud)
        annuaire[d["id"]] = noeud
        positions[noeud] = (d["x"], d["y"])

    # 2) Les arêtes ensuite : leurs deux noeuds existent déjà
    for d in donnees["aretes"]:
        arete = Arete(
            annuaire[d["depart"]],
            annuaire[d["arrive"]],
            taux_acide=d["taux_acide"],
            accessibilite=d["accessibilite"],
            capacite_max=d["capacite_max"],
            taux_occupation=d["taux_occupation"],
            statut=Statut[d["statut"]],
            largeur=d["largeur"],
            longueur=d["longueur"],
            nb_pheromones=d["nb_pheromones"],
            identifiant=UUID(d["id"]),
            # Absent du fichier : l'arête est à double sens
            double_sens=d.get("double_sens", True),
        )
        # Range l'arête dans le graphe et dans les noeuds d'où on peut l'emprunter
        graph.ajouter_arete(arete)

    return graph, positions
