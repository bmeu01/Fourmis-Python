"""Teste le chargement du JSON, sans ouvrir la fenêtre.

Lancer avec : python test_chargement.py
"""

from pathlib import Path

from model.chargement import charger_json

# Le chemin part de ce fichier : le test marche depuis n'importe quel dossier
FICHIER = Path(__file__).parent / "data" / "graphe_exemple.json"


def nom(noeud):
    """Renvoie un nom court. Le dernier signe de l'id suffit dans l'exemple."""
    return f"{type(noeud).__name__} ...{str(noeud.id)[-1].upper()}"


def verifier(description, obtenu, attendu):
    """Affiche le résultat d'un contrôle puis renvoie True s'il réussit."""
    resultat = "OK   " if obtenu == attendu else "ECHEC"
    print(f"{resultat} {description} : {obtenu} (attendu : {attendu})")
    return obtenu == attendu


graph, positions = charger_json(FICHIER)

print("Graphe chargé :")
for noeud in graph.noeuds:
    destinations = ", ".join(nom(a.get_autre_noeud(noeud)) for a in noeud.aretes)
    print(f"  {nom(noeud)} {positions[noeud]} -> {destinations}")
print()

resultats = [
    verifier("nombre de noeuds", len(graph.noeuds), 4),
    verifier("nombre d'arêtes", len(graph.aretes), 5),
    verifier("nombre de nids", len(graph.nids), 1),
    verifier("chemins qui partent du nid", len(graph.nids[0].aretes), 3),
    verifier(
        "les arêtes pointent vers les noeuds du graphe",
        all(a.depart in graph.noeuds and a.arrive in graph.noeuds for a in graph.aretes),
        True,
    ),
]

print()
print("Tout est bon !" if all(resultats) else "Il y a au moins un échec.")
