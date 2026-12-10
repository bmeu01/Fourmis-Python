"""Pour l'affichage seulement : une trace de phéromone se dessine petit à petit derrière la fourmi.

Dans le modèle, la phéromone est posée sur toute l'arête dès que la fourmi s'y
engage (les autres fourmis peuvent donc la suivre tout de suite). À l'écran, on
ne montre que la partie déjà parcourue : la trace s'allonge derrière la fourmi
et couvre toute la galerie quand elle arrive au bout.
"""

from model.arete import Arete
from model.enums import TypePheromone
from model.exploratrice import Exploratrice


class TracesProgressives:
    def __init__(self, graph):
        self.graph = graph
        # {(arête, sorte): [part couverte depuis le départ, part couverte depuis l'arrivée]}
        # Une part va de 0 à 1 ; si les deux font 1 ou plus à elles deux, la trace est entière
        self.couverture = {}

    def actualiser(self):
        """À appeler à chaque image, après le tick du moteur."""
        # Les exploratrices en marche, rangées par arête et par sorte de phéromone posée
        en_marche = {}
        for fourmi in self.graph.fourmis:
            if not (isinstance(fourmi, Exploratrice) and fourmi.est_vivante and isinstance(fourmi.position, Arete)):
                continue
            sorte = TypePheromone.NOURRITURE if fourmi.a_nourriture else TypePheromone.DEPLACEMENT
            depuis_depart = fourmi.noeud_origine is fourmi.position.depart
            en_marche.setdefault((fourmi.position, sorte), []).append((depuis_depart, fourmi.progression))

        for arete in self.graph.aretes:
            for sorte in TypePheromone:
                cle = (arete, sorte)
                if arete.quantite_totale(sorte) <= 0:
                    self.couverture.pop(cle, None)  # évaporée : la prochaine repartira de zéro
                    continue
                marcheuses = en_marche.get(cle, [])
                parts = self.couverture.get(cle)
                if parts is None:
                    # Une trace qui vient d'apparaître part de la fourmi qui l'a posée ; une
                    # trace déjà là sans personne dessus (au lancement par exemple) est entière
                    parts = self.couverture[cle] = [0.0, 0.0] if marcheuses else [1.0, 1.0]
                if not marcheuses:
                    parts[0] = parts[1] = 1.0  # la fourmi est arrivée : toute la galerie est marquée
                for depuis_depart, progression in marcheuses:
                    k = 0 if depuis_depart else 1
                    parts[k] = max(parts[k], progression)

    def parts(self, arete, sorte):
        """(part depuis le départ, part depuis l'arrivée) de la trace à dessiner, de 0 à 1."""
        parts = self.couverture.get((arete, sorte))
        return (1.0, 1.0) if parts is None else (parts[0], parts[1])
