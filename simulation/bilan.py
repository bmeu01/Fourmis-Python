"""Le bilan de fin : ce qui s'est passé pendant la partie, équipe par équipe.

L'interface l'affiche dans une fenêtre. texte() en donne une version écrite.
"""

from collections import Counter

from model.enums import TypeFourmi

EN_VIE, VAINCUE, ELIMINEE = "En vie", "Vaincue", "Éliminée"
ORDRE_STATUTS = (EN_VIE, VAINCUE, ELIMINEE)
NOMS_TYPES = {
    TypeFourmi.EXPLORATRICE: "exploratrices",
    TypeFourmi.POMPIER: "pompiers",
    TypeFourmi.GUERRIERE: "guerrières",
    TypeFourmi.VOLEUSE: "voleuses",
}


def duree_lisible(secondes):
    """125.3 donne "2 min 05 s"."""
    minutes, secondes = divmod(round(secondes), 60)
    if minutes == 0:
        return f"{secondes} s"
    return f"{minutes} min {secondes:02d} s"


class BilanEquipe:
    def __init__(self, nid, vivantes):
        self.nid = nid
        self.nom = nid.nom_equipe
        self.stats = nid.stats
        self.vivantes = vivantes  # {TypeFourmi: fourmis encore en vie}
        self.reserve = nid.stock
        if self.stats.temps_elimination is not None:
            self.statut = ELIMINEE
        elif self.stats.perdue:
            self.statut = VAINCUE
        else:
            self.statut = EN_VIE


class Bilan:
    def __init__(self, moteur, arretee_a_la_main=False):
        graph = moteur.graph
        self.duree = moteur.temps
        self.arretee_a_la_main = arretee_a_la_main
        self.equipe_eliminee = moteur.equipe_eliminee
        self.fin = moteur.fin
        self.survivante = moteur.survivante
        self.prolongation = moteur.prolongation
        self.peut_continuer = moteur.peut_prolonger()  # la dernière équipe peut continuer seule

        vivantes = Counter((f.nid, f.type_fourmi) for f in graph.fourmis if f.est_vivante)
        self.equipes = [
            BilanEquipe(nid, Counter({t: vivantes[(nid, t)] for t in TypeFourmi}))
            for nid in graph.nids
        ]
        # Classement : les équipes en vie d'abord, puis la plus grosse réserve
        self.equipes.sort(key=lambda e: (ORDRE_STATUTS.index(e.statut), -e.reserve))

        self.nourriture_au_depart = sum(moteur.stocks.values())
        self.nourriture_restante = sum(n.quantite for n in moteur.stocks)
        self.lieux_acides = sum(1 for lieu in graph.noeuds + graph.aretes if lieu.taux_acide > 0)

    @property
    def gagnante(self):
        """L'équipe en tête du classement, si elle est encore en vie."""
        if self.equipes and self.equipes[0].statut == EN_VIE:
            return self.equipes[0]
        return None

    def raison(self):
        if self.fin == "derniere_equipe":
            return (f"Il ne reste que {self.survivante.nom_equipe} : toutes les autres équipes "
                    f"sont éliminées. Elle peut continuer seule.")
        if self.fin == "toutes_eliminees" and self.prolongation:
            return f"{self.survivante.nom_equipe} a continué seule jusqu'à sa dernière fourmi."
        if self.fin == "toutes_eliminees":
            return "Toutes les équipes sont éliminées."
        if self.equipe_eliminee is not None:
            stats = self.equipe_eliminee.stats
            return (
                f"{self.equipe_eliminee.nom_equipe} a perdu sa dernière exploratrice "
                f"à {duree_lisible(stats.temps_defaite)}, puis toutes ses fourmis "
                f"à {duree_lisible(stats.temps_elimination)}."
            )
        if self.arretee_a_la_main:
            return "Simulation arrêtée à la main."
        return "Simulation en cours."

    def texte(self):
        lignes = [
            "Bilan de la simulation",
            f"Durée : {duree_lisible(self.duree)}",
            self.raison(),
            f"Nourriture : {self.nourriture_au_depart - self.nourriture_restante} "
            f"prises sur {self.nourriture_au_depart}",
            f"Lieux encore acides : {self.lieux_acides}",
            "",
        ]
        for rang, equipe in enumerate(self.equipes, 1):
            s = equipe.stats
            fourmis = ", ".join(
                f"{equipe.vivantes[t]}/{s.nees[t]} {nom}" for t, nom in NOMS_TYPES.items() if s.nees[t]
            )
            lignes += [
                f"{rang}. {equipe.nom} : {equipe.statut}",
                f"   en vie : {fourmis or 'aucune fourmi'}",
                f"   mortes : {s.causes['acide']} par l'acide, {s.causes['faim']} de faim",
                f"   nourriture : {s.nourriture_rapportee} rapportée, {s.nourriture_volee} volée, "
                f"{s.nourriture_perdue} perdue, réserve {equipe.reserve}",
                f"   attaques à l'acide : {s.attaques}, salles éteintes : {s.extinctions}",
            ]
        return "\n".join(lignes)
