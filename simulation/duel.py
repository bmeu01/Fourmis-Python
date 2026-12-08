"""Trois méthodes pour aller du nid à une salle : laquelle est la meilleure ?

1. les fourmis avec phéromones : le vrai moteur du projet tourne sur une copie du
   terrain, où la salle visée est la seule nourriture ;
2. Dijkstra sur la longueur des tunnels : le plus court chemin ;
3. Dijkstra "moins encombré" : longueur x (1 + 3 x occupation).

Pour chacune on note le chemin obtenu (longueur, tunnels, occupation) et son
coût : le temps de calcul et le nombre d'opérations donné par sa complexité.

- Fourmis, O(T x d) : à chacun de ses T pas, une fourmi regarde les d tunnels de
  la salle. On additionne ces tunnels pendant l'essai.
- Dijkstra, O((N + A) log N) : on calcule la formule avec les N salles et les A
  tunnels de la carte (logarithme en base 2).

La complexité donne un ordre de grandeur : elle ignore les facteurs constants.

Dans la copie, les fourmis n'ont pas faim : on compare seulement la recherche du
chemin. Elle est aussi sans acide et sans autres fourmis.
"""

import math
import random
import time
from collections import Counter

from model.arete import Arete
from model.enums import GameState
from model.exploratrice import Exploratrice
from model.fourmis import cout_encombrement, cout_longueur
from model.graph import Graph
from model.marecage import Marecage
from model.nid import Nid
from model.noeud import Noeud
from model.nourriture import Nourriture
from simulation.analyse_chemins import Chemin, dijkstra
from simulation.moteur_simulation import MoteurSimulation

ALLERS_VOULUS = 150  # l'essai des fourmis s'arrête après ce nombre d'arrivées
DUREE_MAX = 600.0  # ou après ce nombre de secondes simulées
DERNIERS = 30  # le chemin des fourmis est jugé sur ces dernières arrivées
PAS = 0.25  # secondes simulées calculées en une fois
REPETITIONS = 15  # Dijkstra est si rapide qu'on le chronomètre plusieurs fois

NOMS = ("Fourmis + phéromones", "Dijkstra : plus court", "Dijkstra : moins encombré")
FOURMIS_D_ESSAI = 25
BUDGET = 0.025  # secondes de calcul données aux fourmis d'essai à chaque image
RAFRAICHIR = 0.5  # secondes entre deux nouveaux calculs de Dijkstra (la foule change)


class _FourmiSansFaim(Exploratrice):
    """Une exploratrice qui compte ses pas, les tunnels regardés, et n'a jamais faim."""

    compteur = None  # Counter partagé par toutes les fourmis d'un essai

    def sEngager(self, arete):
        # Pour choisir, elle a regardé tous les tunnels de la salle qu'elle quitte
        self.compteur["operations"] += len(self.position.aretes)
        self.compteur["pas"] += 1
        super().sEngager(arete)

    def seNourrir(self):
        self.manger()


def forme_carte(graph):
    """Change dès qu'on ajoute une salle ou un tunnel."""
    return len(graph.noeuds), len(graph.aretes), sum(a.double_sens for a in graph.aretes)


def distances_en_tunnels(depart):
    """{noeud: nombre de tunnels depuis "depart"}, en respectant les sens uniques."""
    distances = {depart: 0}
    file = [depart]
    for noeud in file:  # la liste grandit pendant la boucle
        for arete in noeud.aretes:
            voisin = arete.get_autre_noeud(noeud)
            if voisin not in distances:
                distances[voisin] = distances[noeud] + 1
                file.append(voisin)
    return distances


def nom_salle(graph, noeud):
    """Le même nom partout : "Nourriture 2", "Salle 14" ou le nom de l'équipe pour un nid."""
    if noeud in graph.nids:
        return f"Nid {noeud.nom_equipe}"
    nourritures = [n for n in graph.noeuds if isinstance(n, Nourriture)]
    if noeud in nourritures:
        return f"Nourriture {nourritures.index(noeud) + 1}"
    return f"Salle {graph.noeuds.index(noeud) + 1}"


def salle_lointaine(graph, nid, sauf=None, hasard=random):
    """Une salle au hasard parmi les plus éloignées du nid, ou None."""
    distances = distances_en_tunnels(nid)
    plus_loin = max(distances.values())
    choix = [n for n in graph.noeuds
             if n is not sauf and n not in graph.nids and distances.get(n, 0) >= 0.7 * plus_loin > 0]
    return hasard.choice(choix) if choix else None


def copier_terrain(graph, nid, cible):
    """Renvoie (copie du graphe, {noeud copié: noeud d'origine}).

    La copie garde la forme du terrain. Seul "nid" reste un nid, seule "cible"
    contient de la nourriture.
    """
    copie, copies, origines = Graph(), {}, {}
    for noeud in graph.noeuds:
        options = dict(capacite_max=noeud.capacite_max, accessibilite=noeud.accessibilite)
        if noeud is nid:
            nouveau = Nid(nid.nom_equipe, **options)
            copie.ajouter_nid(nouveau)
        elif noeud is cible:
            nouveau = Nourriture(10 ** 9, **options)
        else:
            nouveau = Noeud(**options)
        copie.ajouter_noeud(nouveau)
        copies[noeud] = nouveau
        origines[nouveau] = noeud
    for arete in graph.aretes:
        copie.ajouter_arete(Arete(copies[arete.depart], copies[arete.arrive], longueur=arete.longueur,
                                  capacite_max=arete.capacite_max, accessibilite=arete.accessibilite,
                                  double_sens=arete.double_sens))
    for zone in graph.zones:
        copie.ajouter_zone(Marecage([copies[n] for n in zone.liste_noeuds], zone.capacite_max, zone.nom))
    return copie, origines


class Resultat:
    """Les mesures d'une méthode."""

    def __init__(self, nom):
        self.nom = nom
        self.chemin = None  # un Chemin sur le vrai graphe
        self.operations = 0  # le nombre d'opérations selon la complexité
        self.calcul = ""  # la formule avec les chiffres de la carte
        self.temps_calcul = None  # secondes de calcul

    @property
    def longueur(self):
        return None if self.chemin is None else self.chemin.longueur

    @property
    def etapes(self):
        return None if self.chemin is None else self.chemin.etapes

    @property
    def occupation(self):
        return None if self.chemin is None else self.chemin.encombrement()


class Duel:
    """La comparaison des trois méthodes, du nid "nid" à la salle "cible".

    Dijkstra répond tout de suite. Les fourmis ont besoin de temps : l'affichage
    appelle avancer() à chaque image jusqu'à ce que "fini" soit vrai.
    """

    def __init__(self, graph, nid, cible, fourmis=25):
        self.graph = graph
        self.nid = nid
        self.cible = cible
        self.nombre_fourmis = max(1, fourmis)
        self.resultats = [Resultat(nom) for nom in NOMS]
        self.distance_tunnels = distances_en_tunnels(nid).get(cible)
        self.rafraichir()

        copie, self.origines = copier_terrain(graph, nid, cible)
        self.compteur = Counter()
        classe = type("FourmiDEssai", (_FourmiSansFaim,), {"compteur": self.compteur})
        self.moteur = MoteurSimulation(copie, GameState.MENU)
        self.moteur.effectifs = {classe: self.nombre_fourmis}
        self.moteur.start_sim()
        self.nid_copie = copie.nids[0]
        self.cible_copie = next(n for n in copie.noeuds if self.origines[n] is cible)
        self.fini = self.distance_tunnels is None
        self.temps_fourmis = 0.0
        self.premiere_arrivee = None  # secondes simulées
        self.operations_premiere_arrivee = None

    # ---------- Dijkstra ----------

    def rafraichir(self):
        """Refait les deux Dijkstra sur le terrain tel qu'il est maintenant."""
        salles, tunnels = len(self.graph.noeuds), len(self.graph.aretes)
        for resultat, cout in zip(self.resultats[1:], (cout_longueur, cout_encombrement)):
            resultat.chemin = dijkstra(self.nid, self.cible, cout)
            resultat.operations = round((salles + tunnels) * math.log2(max(2, salles)))
            resultat.calcul = f"({salles} + {tunnels}) × log2 {salles}"
            debut = time.perf_counter()
            for _ in range(REPETITIONS):
                dijkstra(self.nid, self.cible, cout)
            resultat.temps_calcul = (time.perf_counter() - debut) / REPETITIONS

    # ---------- Les fourmis ----------

    @property
    def trajets(self):
        return self.nid_copie.stats.trajets.get(self.cible_copie, [])

    @property
    def arrivees(self):
        return self.nid_copie.stats.nourriture_rapportee

    @property
    def progression(self):
        if self.fini:
            return 1.0
        return min(1.0, max(len(self.trajets) / ALLERS_VOULUS, self.moteur.temps / DUREE_MAX))

    def avancer(self, budget=0.012):
        """Fait tourner les fourmis pendant environ "budget" secondes de calcul."""
        if self.fini:
            return
        debut = time.perf_counter()
        while time.perf_counter() - debut < budget:
            self.moteur.avancer(PAS)
            if self.premiere_arrivee is None and self.trajets:
                self.premiere_arrivee = self.moteur.temps
                self.operations_premiere_arrivee = self.compteur["operations"]
            if len(self.trajets) >= ALLERS_VOULUS or self.moteur.temps >= DUREE_MAX or self.moteur.terminee:
                self.fini = True
                break
        self.temps_fourmis += time.perf_counter() - debut
        self._noter_fourmis()

    def _noter_fourmis(self):
        """Le chemin des fourmis : celui qu'elles ont le plus pris lors des dernières arrivées."""
        resultat = self.resultats[0]
        pas, resultat.operations = self.compteur["pas"], self.compteur["operations"]
        if pas:  # T x d, avec d la moyenne des tunnels par salle traversée
            d = f"{resultat.operations / pas:.1f}".replace(".", ",")
            resultat.calcul = f"{pas:,}".replace(",", " ") + f" × {d}"
        resultat.temps_calcul = self.temps_fourmis
        derniers = self.trajets[-DERNIERS:]
        if not derniers:
            return
        frequents = Counter(tuple(t.noeuds) for t in derniers)
        # À égalité de fréquence, le plus court
        suite = max(frequents, key=lambda s: (frequents[s], -len(s)))
        noeuds = [self.origines[n] for n in suite]
        aretes = []
        for a, b in zip(noeuds, noeuds[1:]):
            entre = [arete for arete in a.aretes if arete.get_autre_noeud(a) is b]
            aretes.append(min(entre, key=lambda arete: arete.longueur))
        resultat.chemin = Chemin(noeuds, aretes)

    def conclusion(self):
        """Une ou deux phrases qui disent qui gagne."""
        fourmis, court = self.resultats[0], self.resultats[1]
        if court.chemin is None:
            return ["Aucun chemin ne mène à cette salle."]
        if fourmis.chemin is None:
            if self.fini:
                return ["Les fourmis n'ont jamais trouvé cette salle. Dijkstra, lui, la trouve toujours."]
            return ["Les fourmis cherchent encore..."]
        ecart = fourmis.longueur / court.longueur - 1 if court.longueur else 0.0
        if ecart < 0.005:
            chemin = "Les fourmis ont trouvé le plus court chemin."
        else:
            chemin = f"Le chemin des fourmis est {ecart * 100:.0f} % plus long que le plus court."
        rapport = fourmis.operations / max(1, court.operations)
        cout = f"D'après les complexités, les fourmis font {rapport:.0f} fois plus d'opérations que Dijkstra."
        return [chemin, cout]


class Comparateur:
    """Garde l'équipe et la destination choisies, et la comparaison qui va avec.

    La fenêtre 2D et la fenêtre 3D partagent le même : elles montrent donc les
    mêmes chiffres.
    """

    def __init__(self, graph):
        self.graph = graph
        self.nid = None
        self.cible = None
        self.duel = None
        self._forme = None  # change quand on modifie la carte
        self._temps = 0.0

    def preparer(self):
        """Complète les choix et crée la comparaison si besoin. Renvoie le Duel ou None."""
        graph = self.graph
        forme = forme_carte(graph)
        if forme != self._forme:
            self._forme, self.duel = forme, None
        if self.nid not in graph.nids:
            self.nid = graph.nids[0] if graph.nids else None
        if self.nid is None:
            self.duel = None
            return None
        if self.cible not in graph.noeuds or self.cible is self.nid:
            self.cible = self._cible_de_depart()
        if self.cible is None:
            self.duel = None
        elif self.duel is None or self.duel.nid is not self.nid or self.duel.cible is not self.cible:
            self.duel = Duel(graph, self.nid, self.cible, FOURMIS_D_ESSAI)
        return self.duel

    def _cible_de_depart(self):
        """La nourriture la plus éloignée du nid, sinon une salle lointaine."""
        distances = distances_en_tunnels(self.nid)
        nourritures = [n for n in self.nourritures() if n in distances]
        if nourritures:
            return max(nourritures, key=distances.get)
        return salle_lointaine(self.graph, self.nid)

    def nourritures(self):
        return [n for n in self.graph.noeuds if isinstance(n, Nourriture)]

    def au_hasard(self):
        """Vise une autre salle, au hasard parmi les plus éloignées du nid."""
        if self.preparer() is not None:
            self.cible = salle_lointaine(self.graph, self.nid, sauf=self.cible) or self.cible

    def equipe_suivante(self):
        if self.preparer() is not None:
            nids = self.graph.nids
            self.nid = nids[(nids.index(self.nid) + 1) % len(nids)]

    def nourriture_suivante(self):
        nourritures = self.nourritures()
        if nourritures:
            suivante = nourritures.index(self.cible) + 1 if self.cible in nourritures else 0
            self.cible = nourritures[suivante % len(nourritures)]

    def avancer(self, duree):
        """À appeler à chaque image tant que la comparaison est affichée."""
        duel = self.preparer()
        if duel is None:
            return
        duel.avancer(BUDGET)
        self._temps += duree
        if self._temps >= RAFRAICHIR:
            self._temps = 0.0
            duel.rafraichir()
