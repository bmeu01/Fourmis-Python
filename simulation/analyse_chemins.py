"""Compare le chemin trouvé par les fourmis avec trois algorithmes de graphe.

Pour une équipe et une source de nourriture :
- les fourmis : les vrais allers des exploratrices, guidées par les phéromones ;
- la piste : le chemin qu'on obtient en suivant, depuis le nid, la phéromone
  "nourriture" la plus forte de l'équipe ;
- le moins d'étapes : Dijkstra où chaque tunnel coûte 1 (un parcours en largeur) ;
- le plus court chemin : Dijkstra sur la longueur des tunnels ;
- Kruskal : le chemin dans l'arbre couvrant de poids minimal ;
- le moins encombré : Dijkstra avec le coût longueur x (1 + 3 x occupation),
  celui des voleuses.
"""

import heapq
from itertools import count

from model.enums import TypePheromone
from model.fourmis import cout_encombrement, cout_longueur


def cout_etape(arete, voisin):
    """Moins d'étapes : chaque tunnel coûte 1, quelle que soit sa longueur."""
    return 1


class Chemin:
    """Une suite de noeuds reliés par des arêtes, avec ses mesures."""

    def __init__(self, noeuds, aretes):
        self.noeuds = noeuds
        self.aretes = aretes

    @property
    def longueur(self):
        return sum(a.longueur for a in self.aretes)

    @property
    def nombre_noeuds(self):
        return len(self.noeuds)

    @property
    def etapes(self):
        """Le nombre de tunnels traversés."""
        return len(self.noeuds) - 1

    def encombrement(self):
        """Occupation moyenne des salles et tunnels traversés, de 0 à 1.

        Le nid et la nourriture, toujours pleins de monde, ne comptent pas.
        """
        lieux = self.noeuds[1:-1] + self.aretes
        if not lieux:
            return 0.0
        return sum(lieu.taux_occupation for lieu in lieux) / len(lieux)

    def fourmis_croisees(self):
        lieux = self.noeuds[1:-1] + self.aretes
        return sum(len(lieu.fourmis_dans_racine) for lieu in lieux)


def dijkstra(depart, arrivee, cout=cout_longueur, compteur=None):
    """Le meilleur chemin selon "cout", ou None. Complexité O((N + A) log N).

    "compteur" (un Counter) reçoit le nombre de tunnels examinés.
    """
    ordre = count()
    a_visiter = [(0.0, next(ordre), depart)]
    meilleur = {depart: 0.0}
    venu_par = {depart: None}  # {noeud: (noeud précédent, arête)}
    while a_visiter:
        distance, _, noeud = heapq.heappop(a_visiter)
        if noeud is arrivee:
            return _remonter(venu_par, arrivee)
        if distance > meilleur[noeud]:
            continue  # une entrée périmée : un chemin plus court a déjà été trouvé
        for arete in noeud.aretes:
            if compteur is not None:
                compteur["tunnels"] += 1
            voisin = arete.get_autre_noeud(noeud)
            nouvelle = distance + cout(arete, voisin)
            if nouvelle < meilleur.get(voisin, float("inf")):
                meilleur[voisin] = nouvelle
                venu_par[voisin] = (noeud, arete)
                heapq.heappush(a_visiter, (nouvelle, next(ordre), voisin))
    return None


def _remonter(venu_par, arrivee):
    noeuds, aretes = [arrivee], []
    while venu_par[noeuds[-1]] is not None:
        precedent, arete = venu_par[noeuds[-1]]
        noeuds.append(precedent)
        aretes.append(arete)
    return Chemin(noeuds[::-1], aretes[::-1])


def kruskal(graph):
    """L'arbre couvrant de poids minimal : un ensemble d'arêtes.

    Les arêtes sont prises de la plus courte à la plus longue. Une arête est
    gardée si elle relie deux morceaux encore séparés (structure union-find).
    Complexité : O(A log A) pour le tri.
    """
    parent = {n: n for n in graph.noeuds}

    def chef(n):
        while parent[n] is not n:
            parent[n] = parent[parent[n]]  # raccourcit le chemin vers le chef
            n = parent[n]
        return n

    arbre = set()
    for arete in sorted(graph.aretes, key=lambda a: a.longueur):
        a, b = chef(arete.depart), chef(arete.arrive)
        if a is not b:
            parent[a] = b
            arbre.add(arete)
    return arbre


def chemin_dans_arbre(arbre, depart, arrivee):
    """Le seul chemin entre deux noeuds d'un arbre (parcours en largeur)."""
    voisins = {}
    for arete in arbre:
        voisins.setdefault(arete.depart, []).append((arete.arrive, arete))
        voisins.setdefault(arete.arrive, []).append((arete.depart, arete))
    venu_par = {depart: None}
    file = [depart]
    for noeud in file:
        if noeud is arrivee:
            return _remonter(venu_par, arrivee)
        for voisin, arete in voisins.get(noeud, []):
            if voisin not in venu_par:
                venu_par[voisin] = (noeud, arete)
                file.append(voisin)
    return None


def piste_pheromones(nid, nourritures):
    """Suit la phéromone "nourriture" la plus forte de l'équipe, depuis le nid.

    Renvoie (chemin, nourriture atteinte) ou (None, None) si la piste s'arrête.
    """
    noeuds, aretes, vus = [nid], [], {nid}
    while noeuds[-1] not in nourritures:
        ici = noeuds[-1]
        choix = [
            (a.quantite_pheromone(nid, TypePheromone.NOURRITURE), a)
            for a in ici.aretes
            if a.get_autre_noeud(ici) not in vus
        ]
        choix = [(q, a) for q, a in choix if q > 0]
        if not choix:
            return None, None
        _, arete = max(choix, key=lambda c: c[0])
        suivant = arete.get_autre_noeud(ici)
        aretes.append(arete)
        noeuds.append(suivant)
        vus.add(suivant)
    return Chemin(noeuds, aretes), noeuds[-1]


def reseau_pheromones(graph, nid):
    """Les arêtes où l'équipe a laissé de la phéromone : son réseau de pistes."""
    return {
        a
        for a in graph.aretes
        if a.quantite_pheromone(nid, TypePheromone.NOURRITURE) > 0
        or a.quantite_pheromone(nid, TypePheromone.DEPLACEMENT) > 0
    }


class Comparaison:
    """Toutes les mesures pour une équipe et une source de nourriture."""

    def __init__(self, nid, nourriture, arbre, piste):
        self.nid = nid
        self.nourriture = nourriture
        self.trajets = list(nid.stats.trajets.get(nourriture, []))
        self.plus_court = dijkstra(nid, nourriture, cout_longueur)
        self.moins_etapes = dijkstra(nid, nourriture, cout_etape)
        self.moins_encombre = dijkstra(nid, nourriture, cout_encombrement)
        self.kruskal = chemin_dans_arbre(arbre, nid, nourriture)
        self.piste = piste  # le Chemin de la piste, s'il mène à cette nourriture

    @property
    def nombre_trajets(self):
        return len(self.trajets)

    def moyenne(self, mesure, derniers=None):
        trajets = self.trajets[-derniers:] if derniers else self.trajets
        if not trajets:
            return None
        return sum(getattr(t, mesure) for t in trajets) / len(trajets)

    def meilleur_trajet(self):
        return min(self.trajets, key=lambda t: t.longueur, default=None)

    def efficacite_etapes(self, derniers=20):
        """Étapes du meilleur chemin possible / étapes vraiment faites, sur les derniers allers.

        100 % : les fourmis prennent un chemin avec le moins d'étapes possible.
        50 % : elles font deux fois trop d'étapes (détours compris).
        """
        faites = self.moyenne("etapes", derniers)
        if not faites or self.moins_etapes is None:
            return None
        return min(1.0, self.moins_etapes.etapes / faites)

    def efficacite(self, derniers=20):
        """Plus court chemin / distance vraiment marchée, sur les derniers allers.

        100 % : les fourmis vont droit au but. 50 % : elles marchent deux fois trop.
        """
        marchee = self.moyenne("distance_marchee", derniers)
        if not marchee or self.plus_court is None:
            return None
        return min(1.0, self.plus_court.longueur / marchee)


class Analyse:
    """Les comparaisons de toutes les équipes, refaites à la demande."""

    def __init__(self, graph, nourritures):
        self.graph = graph
        self.nourritures = list(nourritures)
        self.arbre = kruskal(graph)
        self.longueur_arbre = sum(a.longueur for a in self.arbre)
        self.comparaisons = {}  # {nid: [Comparaison par nourriture]}
        self.pistes = {}  # {nid: (Chemin, nourriture) ou (None, None)}
        self.reseaux = {}  # {nid: arêtes avec phéromones}
        self.actualiser()

    def actualiser(self):
        ensemble = set(self.nourritures)
        for nid in self.graph.nids:
            piste, cible = piste_pheromones(nid, ensemble)
            self.pistes[nid] = (piste, cible)
            self.reseaux[nid] = reseau_pheromones(self.graph, nid)
            self.comparaisons[nid] = [
                Comparaison(nid, n, self.arbre, piste if cible is n else None)
                for n in self.nourritures
            ]
