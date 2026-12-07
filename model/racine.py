"""La classe de base des noeuds et des arêtes."""
from model.enums import TypeFourmi

from uuid import uuid4

# Augmentation du taux d'acide à chaque étape de propagation
COEF_ACIDE = 0.2
# À partir de ce taux, un noeud ou une arête contamine ses voisins
SEUIL_CONTAGION = 0.6
# Valeur de "accessibilite" d'une zone fleurie : les guerrières n'y vont pas
ZONE_FLEURIE = "FLEURI"


class Racine:
    """Les caractéristiques communes aux noeuds et aux arêtes.

    Le programme ne crée jamais une Racine seule. Il crée un Noeud ou une Arete,
    qui héritent de ces caractéristiques.
    """

    def __init__(
        self,
        taux_acide,
        accessibilite,
        capacite_max,
        taux_occupation,
        statut,
        identifiant=None,
    ):
        # Sans identifiant fourni, le programme en crée un nouveau et unique
        self.id = identifiant if identifiant is not None else uuid4()
        self.taux_acide = taux_acide  # de 0 (aucun acide) à 1
        # "O" : ouvert à toutes les fourmis. ZONE_FLEURIE : interdit aux guerrières.
        self.accessibilite = accessibilite
        self.capacite_max = capacite_max  # poids total de fourmis accepté ici
        self.taux_occupation = taux_occupation  # de 0 (vide) à 1 (plein)
        self.statut = statut  # pas encore utilisé
        # Les fourmis vivantes qui sont ici. C'est la seule liste de ce genre :
        # un Noeud et une Arete l'héritent de Racine.
        self.fourmis_dans_racine = []
        # Les fourmis mortes ici, qui restent DUREE_AGONIE secondes (voir le moteur)
        self.cadavres = []
        # Le nid de l'équipe qui a lancé l'acide ici (None : acide posé à la main)
        self.equipe_acide = None

    # ---------- Les fourmis présentes ----------

    def ajouterFourmisDansRacine(self, fourmi):
        if fourmi not in self.fourmis_dans_racine:
            self.fourmis_dans_racine.append(fourmi)
            self.mettreAJourOccupation()

    def retirerFourmisDansRacine(self, fourmi):
        if fourmi in self.fourmis_dans_racine:
            # remove() enlève l'objet ; pop() attend une position dans la liste
            self.fourmis_dans_racine.remove(fourmi)
            self.mettreAJourOccupation()

    def viderFourmisDansRacine(self):
        self.fourmis_dans_racine.clear()
        self.cadavres.clear()
        self.mettreAJourOccupation()

    def calculerPoidTotal(self):
        poid_total = 0
        for fourmi in self.fourmis_dans_racine:
            poid_total += fourmi.poid
        for cadavre in self.cadavres:  # un corps prend encore sa place
            poid_total += cadavre.poid
        return poid_total

    def mettreAJourOccupation(self):
        """Recalcule taux_occupation à partir des fourmis présentes."""
        if self.capacite_max > 0:
            self.taux_occupation = self.calculerPoidTotal() / self.capacite_max
        else:
            self.taux_occupation = 1.0

    def respirable(self, fourmi):
        """Renvoie True si la fourmi peut survivre à l'acide ici."""
        return self.taux_acide <= fourmi.resistance_acide

    def est_fleuri(self):
        return self.accessibilite == ZONE_FLEURIE

    def protege_de_l_acide(self):
        """True si l'acide ne peut pas exister ici. Le marécage remplace cette règle."""
        return False

    def estAccessible(self, fourmi):
        """Renvoie True si la fourmi peut entrer ici (place, air et droit d'entrer)."""
        if self.est_fleuri() and not fourmi.entre_zone_fleurie:
            return False
        if fourmi in self.fourmis_dans_racine:
            assez_de_place = True  # elle y est déjà
        else:
            assez_de_place = self.calculerPoidTotal() + fourmi.poid <= self.capacite_max
        return assez_de_place and self.respirable(fourmi)

    # ---------- L'acide ----------

    def poser_acide(self, coef_acide=COEF_ACIDE, equipe=None):
        """Met au moins coef_acide d'acide sur cet élément.

        "equipe" est le nid de l'équipe qui attaque (None si l'acide est posé à la main).
        """
        if self.protege_de_l_acide():
            return
        self.taux_acide = max(self.taux_acide, coef_acide)
        self.equipe_acide = equipe

    def augmenter_taux_acide(self, coef_acide=COEF_ACIDE):
        """Augmente le taux d'acide d'un palier sans dépasser 1.0."""
        # min() bloque à 1.0. Avec "if taux_suivant < 1.0", 0.8 + 0.2 donne
        # 1.0000000000000002 à cause des arrondis, et le taux restait bloqué à 0.8.
        if self.protege_de_l_acide():
            return
        # Un pompier présent empêche l'acide de monter, sauf s'il a abandonné
        presence_pompier = any(
            f.type_fourmi == TypeFourmi.POMPIER and not getattr(f, "abandon", False)
            for f in self.fourmis_dans_racine
        )
        if not presence_pompier:
            self.taux_acide = min(1.0, self.taux_acide + coef_acide)

    def diminuer_taux_acide(self, quantite):
        """Retire de l'acide sans jamais descendre sous 0."""
        taux_suivant = self.taux_acide - quantite
        # Les arrondis peuvent laisser 0.00000000000000003 : on le compte comme 0
        self.taux_acide = taux_suivant if taux_suivant > 1e-9 else 0.0
        if self.taux_acide == 0.0:
            self.oublier_acide()

    def oublier_acide(self):
        """Sans acide, on oublie qui l'avait lancé."""
        self.equipe_acide = None

    def contaminer(self, coef_acide=COEF_ACIDE, equipe=None):
        """Contamine cet élément s'il n'a pas encore d'acide.

        L'acide qui se propage garde l'équipe qui l'a lancé.
        """
        if self.taux_acide == 0 and not self.protege_de_l_acide():
            self.taux_acide = coef_acide
            self.equipe_acide = equipe

    def est_contagieux(self):
        """Renvoie True si l'acide est assez fort pour contaminer les voisins."""
        return self.taux_acide >= SEUIL_CONTAGION
