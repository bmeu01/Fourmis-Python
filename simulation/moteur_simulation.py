"""Fait avancer la simulation par petits pas de temps."""

import math
from collections import Counter
from uuid import uuid4

from model.arete import Arete
from model.enums import GameState, TypeFourmi
from model.exploratrice import Exploratrice
from model.guerriere import Guerriere
from model.marecage import RALENTISSEMENT
from model.nourriture import Nourriture
from model.pompier import Pompier
from model.statistiques import StatsEquipe
from model.voleuse import Voleuse

SECONDES_PAR_LONGUEUR = 0.2  # temps de marche pour une unité de longueur
DELAI_ENTRE_DEPARTS = 0.2  # secondes entre les départs de deux fourmis d'un nid
SECONDES_ENTRE_PROPAGATIONS = 5.0  # l'acide se propage une fois par intervalle
DUREE_AGONIE = 30.0  # secondes pendant lesquelles une fourmi morte reste là (dans un tunnel, elle le bloque)
PAS_MAX = 0.05  # plus grand pas de temps calculé en une fois, en secondes


class MoteurSimulation:
    """Gère le temps : naissance, déplacements et évaporation.

    Le moteur ne dessine rien. L'interface lit le graphe puis l'affiche.

    La fin de partie :
    1. une équipe perd quand sa dernière exploratrice meurt. Plus personne ne
       nourrit le nid : ses autres fourmis abandonnent. Elles errent au hasard,
       ne travaillent plus (les pompiers n'éteignent plus) et meurent d'épuisement ;
    2. une équipe est éliminée quand sa dernière fourmi est morte ;
    3. la simulation s'arrête quand il ne reste qu'une équipe en vie (fin
       "derniere_equipe") : "terminee" passe à True et le moteur ne bouge plus ;
    4. prolonger() relance alors la partie : la dernière équipe joue seule
       jusqu'à sa mort (fin "toutes_eliminees").
    Avec un seul nid au départ, la partie va directement jusqu'à sa mort.
    """

    def __init__(
        self,
        graph,
        state,
        fourmis_par_nid=5,
        pompiers_par_nid=0,
        guerrieres_par_nid=0,
        voleuses_par_nid=0,
    ):
        self.graph = graph
        self.state = state
        # Nombre de fourmis de chaque type dans chaque nid
        self.effectifs = {
            Exploratrice: fourmis_par_nid,
            Pompier: pompiers_par_nid,
            Guerriere: guerrieres_par_nid,
            Voleuse: voleuses_par_nid,
        }
        self.vitesse = 1  # multiplie le temps : 0 met en pause, 2 va deux fois plus vite
        self.stocks = {}  # {nourriture: quantité au lancement}
        self.acide_initial = {}  # {noeud ou arête: taux d'acide au lancement}
        self.temps_depuis_propagation = 0.0
        self.temps = 0.0  # secondes simulées depuis le lancement
        self.terminee = False
        self.equipe_eliminee = None  # le nid de la première équipe éliminée
        self.fin = None  # pourquoi la partie s'est arrêtée : "derniere_equipe" ou "toutes_eliminees"
        self.survivante = None  # le nid de la dernière équipe en vie
        self.prolongation = False  # True quand la dernière équipe continue seule

    def start_sim(self):
        """Mémorise la nourriture disponible puis crée les fourmis de chaque nid."""
        self.state = GameState.SIMULATION
        self.acide_initial = {
            lieu: lieu.taux_acide for lieu in self.graph.noeuds + self.graph.aretes
        }
        self.stocks = {
            n: n.quantite for n in self.graph.noeuds if isinstance(n, Nourriture)
        }
        self.temps = 0.0
        self.terminee = False
        self.equipe_eliminee = None
        self.fin = None
        self.survivante = None
        self.prolongation = False
        for nid in self.graph.nids:
            nid.stock = 0  # les réserves des nids partent de zéro
            nid.stats = StatsEquipe()
            self.spawn_ants(nid)

    def spawn_ants(self, nid):
        """Crée les fourmis dans leur nid."""
        classes = [c for c, nombre in self.effectifs.items() for _ in range(nombre)]
        for numero, classe in enumerate(classes):
            fourmi = classe(uuid4(), nid)
            nid.stats.nees[fourmi.type_fourmi] += 1
            # Chaque fourmi part un peu après la précédente pour rester visible
            fourmi.attente = numero * DELAI_ENTRE_DEPARTS
            self.graph.ajouter_fourmi(fourmi)

    def tick(self, duree):
        """Avance la simulation de "duree" secondes réelles, fois la vitesse.

        L'interface appelle cette méthode en boucle. Une boucle "while True"
        placée ici bloquerait la fenêtre.
        """
        self.avancer(duree * self.vitesse)

    def avancer(self, duree):
        """Avance de "duree" secondes simulées, sans tenir compte de la vitesse.

        Le bouton "Un pas" s'en sert directement, même quand la vitesse vaut 0.
        """
        # Une fourmi change de position une seule fois par pas. Un grand pas la
        # ralentirait donc. Le moteur le coupe en plusieurs petits pas.
        nombre_de_pas = math.ceil(duree / PAS_MAX)
        for _ in range(nombre_de_pas):
            if self.terminee:
                return  # la partie est finie : plus rien ne bouge
            self._avancer_un_pas(duree / nombre_de_pas)

    def _avancer_un_pas(self, duree):
        self.temps += duree
        for arete in self.graph.aretes:
            arete.evaporer_pheromones(duree)

        # L'acide avance par étapes régulières, pas à chaque image
        self.temps_depuis_propagation += duree
        while self.temps_depuis_propagation >= SECONDES_ENTRE_PROPAGATIONS:
            self.temps_depuis_propagation -= SECONDES_ENTRE_PROPAGATIONS
            # La liste est faite avant : une arête neuve attend l'étape suivante
            aretes_acides = [a for a in self.graph.aretes if a.taux_acide > 0]
            self.graph.propagationAcideNoeud()
            self.graph.propagationAcideArete(aretes_acides)

        for fourmi in self.graph.fourmis:
            if fourmi.est_vivante:
                fourmi.subirAcide(duree)
                fourmi.passerLeTemps(duree)
                if fourmi.abandon:
                    fourmi.sEpuiser(duree)
                self._avancer(fourmi, duree)
            else:
                fourmi.temps_mort += duree

        # Les mortes sont retirées après la boucle : enlever un élément pendant
        # le parcours d'une liste ferait sauter la fourmi suivante
        for fourmi in [f for f in self.graph.fourmis if f.temps_mort >= DUREE_AGONIE]:
            self.graph.retirerFourmi(fourmi)

        self._verifier_equipes()

    def _verifier_equipes(self):
        """Repère l'équipe qui vient de perdre, puis celle qui est éliminée."""
        vivantes = Counter(
            (f.nid, f.type_fourmi) for f in self.graph.fourmis if f.est_vivante
        )
        for nid in self.graph.nids:
            stats = nid.stats
            a_eu_des_exploratrices = stats.nees[TypeFourmi.EXPLORATRICE] > 0
            plus_d_exploratrice = vivantes[(nid, TypeFourmi.EXPLORATRICE)] == 0
            if not stats.perdue and a_eu_des_exploratrices and plus_d_exploratrice:
                stats.temps_defaite = self.temps
                for fourmi in self.graph.fourmis:
                    if fourmi.est_vivante and fourmi.nid is nid:
                        fourmi.abandonner()

            survivantes = sum(vivantes[(nid, t)] for t in TypeFourmi)
            if stats.perdue and stats.temps_elimination is None and survivantes == 0:
                stats.temps_elimination = self.temps
                if self.equipe_eliminee is None:
                    self.equipe_eliminee = nid

        en_vie = [nid for nid in self.graph.nids if nid.stats.temps_elimination is None]
        if not en_vie:
            self._terminer("toutes_eliminees")
        elif len(en_vie) == 1 and len(self.graph.nids) > 1 and not self.prolongation:
            self.survivante = en_vie[0]
            self._terminer("derniere_equipe")

    def _terminer(self, fin):
        self.terminee = True
        self.fin = fin

    def peut_prolonger(self):
        """Vrai si la partie s'est arrêtée parce qu'il ne reste qu'une équipe."""
        return self.terminee and self.fin == "derniere_equipe"

    def prolonger(self):
        """Relance la partie arrêtée : la dernière équipe joue seule jusqu'à sa mort."""
        if self.peut_prolonger():
            self.prolongation = True
            self.terminee = False
            self.fin = None

    def _avancer(self, fourmi, duree):
        if not fourmi.est_vivante:
            return

        if fourmi.attente > 0:
            fourmi.attente -= duree
            return

        # Sur une arête, la fourmi doit finir la traversée avant d'en sortir
        if isinstance(fourmi.position, Arete):
            temps_traversee = fourmi.position.longueur * SECONDES_PAR_LONGUEUR
            if fourmi.position.zone_traversee() is not None:
                temps_traversee *= RALENTISSEMENT  # on avance mal dans l'eau
            fourmi.progression = min(1.0, fourmi.progression + duree / temps_traversee)
            if fourmi.progression < 1.0:
                return

        ancienne_position = fourmi.position
        fourmi.changerPosition(self.graph)
        if fourmi.position is not ancienne_position:
            fourmi.progression = 0.0  # la fourmi commence au début de sa position

    def stop_sim(self):
        """Retire les fourmis et remet le graphe comme avant le lancement."""
        self.state = GameState.CONSTRUCTION
        self.graph.fourmis.clear()
        for lieu in self.graph.noeuds + self.graph.aretes:
            lieu.viderFourmisDansRacine()

        for arete in self.graph.aretes:
            arete.vider_pheromones()
        for lieu, taux in self.acide_initial.items():
            lieu.taux_acide = taux  # l'acide revient comme avant le lancement
        for nourriture, quantite in self.stocks.items():
            nourriture.quantite = quantite
        for nid in self.graph.nids:
            nid.stock = 0
