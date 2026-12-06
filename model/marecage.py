"""Le marécage : une zone spéciale de plusieurs noeuds, au milieu du terrain.

Les règles du marécage :
- les deux équipes peuvent y entrer ;
- un seul nombre maximum de fourmis, partagé par toutes les équipes ;
- dedans, les fourmis sont perdues : elles marchent au hasard ;
- dedans, aucune phéromone n'est posée ;
- il peut y avoir de la nourriture dans le marécage ;
- dans l'eau, les fourmis avancent deux fois moins vite ;
- l'acide ne peut pas y entrer : l'eau le dilue.
"""

from uuid import uuid4

# À partir de ce taux de remplissage, le marécage est "bientôt plein"
SEUIL_BIENTOT_PLEIN = 0.75
# Une traversée de tunnel dans le marécage prend RALENTISSEMENT fois plus de temps
RALENTISSEMENT = 2


class Marecage:
    def __init__(self, liste_noeuds, capacite_max, nom="Marécage", identifiant=None):
        self.id = identifiant if identifiant is not None else uuid4()
        self.nom = nom
        self.capacite_max = capacite_max  # nombre de fourmis, toutes équipes confondues
        self.liste_noeuds = list(liste_noeuds)

        # Chaque noeud sait qu'il fait partie du marécage
        for noeud in self.liste_noeuds:
            noeud.zone = self

    def aretes_internes(self):
        """Renvoie les arêtes dont les deux bouts sont dans le marécage."""
        aretes = set()
        for noeud in self.liste_noeuds:
            for arete in noeud.aretes:
                if arete.get_autre_noeud(noeud) in self.liste_noeuds:
                    aretes.add(arete)
        return aretes

    def contient(self, fourmi):
        """Renvoie True si la fourmi est sur un noeud ou un tunnel du marécage."""
        return fourmi.position in self.liste_noeuds or fourmi.position in self.aretes_internes()

    def nombre_fourmis(self):
        """Compte les fourmis vivantes dans le marécage, toutes équipes confondues."""
        total = 0
        for noeud in self.liste_noeuds:
            total += len(noeud.fourmis_dans_racine)
        for arete in self.aretes_internes():
            total += len(arete.fourmis_dans_racine)
        return total

    def peut_entrer(self, fourmi):
        """Une fourmi déjà dedans peut toujours bouger. Sinon, il faut de la place."""
        if self.contient(fourmi):
            return True
        return self.nombre_fourmis() < self.capacite_max

    def taux_remplissage(self):
        """De 0 (vide) à 1 (plein). L'affichage s'en sert pour la couleur de l'eau."""
        if self.capacite_max <= 0:
            return 1.0
        return min(1.0, self.nombre_fourmis() / self.capacite_max)

    def bientot_plein(self):
        return self.taux_remplissage() >= SEUIL_BIENTOT_PLEIN
