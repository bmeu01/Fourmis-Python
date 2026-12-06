"""La fenêtre de bilan affichée à la fin de la simulation, par-dessus la carte."""

import pygame

from model.enums import TypeFourmi
from simulation.bilan import ELIMINEE, EN_VIE, VAINCUE, duree_lisible
from ui_pygame import couleurs as C
from ui_pygame import widgets as W

LARGEUR_MAX = 1000
HAUTEUR_ENTETE = 168
HAUTEUR_LIGNE = 70
HAUTEUR_PIED = 76
MARGE = 28
TYPES = (TypeFourmi.EXPLORATRICE, TypeFourmi.POMPIER, TypeFourmi.GUERRIERE, TypeFourmi.VOLEUSE)
POIDS = {TypeFourmi.EXPLORATRICE: 1, TypeFourmi.POMPIER: 3, TypeFourmi.GUERRIERE: 2, TypeFourmi.VOLEUSE: 1.5}
# Les colonnes du tableau : (titre, début en part de la largeur utile)
COLONNES = (("ÉQUIPE", 0.0), ("FOURMIS EN VIE / NÉES", 0.21), ("MORTES", 0.57), ("NOURRITURE", 0.68), ("COMBAT", 0.88))
COULEURS_STATUTS = {EN_VIE: (120, 190, 90), VAINCUE: (226, 140, 60), ELIMINEE: (150, 140, 130)}
BLEU_EAU = (110, 172, 235)  # les salles éteintes par les pompiers


class FenetreBilan:
    """Elle capte tous les clics et touches tant qu'elle est ouverte.

    "icone(type, couleur, echelle)" renvoie l'image d'une fourmi.
    "couleur_de(nid)" renvoie la couleur d'une équipe.
    """

    def __init__(self, bilan, polices, icone, couleur_de, fermer, nouvelle_partie=None, continuer=None):
        self.bilan = bilan
        self.polices = polices
        self.icone = icone
        self.couleur_de = couleur_de
        self.boutons = [W.Bouton("Fermer" if nouvelle_partie is None else "Voir la carte", fermer)]
        if nouvelle_partie is not None:
            self.boutons.append(W.Bouton("Nouvelle partie", nouvelle_partie, icone=W.picto_lecture))
        self.continuer = continuer
        if continuer is not None:  # il ne reste qu'une équipe : elle peut jouer seule jusqu'à sa mort
            self.boutons.append(W.Bouton(f"Continuer avec {bilan.survivante.nom_equipe}", continuer,
                                         icone=W.picto_lecture))
        self.rect = pygame.Rect(0, 0, 0, 0)

    def placer(self, taille):
        largeur, hauteur = taille
        l = min(LARGEUR_MAX, largeur - 40)
        h = min(hauteur - 40, HAUTEUR_ENTETE + len(self.bilan.equipes) * HAUTEUR_LIGNE + HAUTEUR_PIED)
        self.rect = pygame.Rect(0, 0, l, h)
        self.rect.center = (largeur // 2, hauteur // 2)
        x = self.rect.right - MARGE
        for bouton in reversed(self.boutons):
            texte = bouton.texte() if callable(bouton.texte) else bouton.texte
            largeur = max(170, self.polices["bouton"].size(texte)[0] + 56)
            bouton.placer(x - largeur, self.rect.bottom - 56, largeur, 38)
            x -= largeur + 12

    # ---------- Les événements ----------

    def evenement(self, ev):
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for bouton in self.boutons:
                if bouton.clic(ev.pos):
                    return
        elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_c and self.continuer is not None:
            self.continuer()
        elif ev.type == pygame.KEYDOWN and ev.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_b):
            self.boutons[0].action()

    # ---------- Le dessin ----------

    def _texte(self, ecran, texte, police, couleur, **position):
        image = self.polices[police].render(texte, True, couleur)
        rect = image.get_rect(**position)
        ecran.blit(image, rect)
        return rect

    def dessiner(self, ecran):
        voile = pygame.Surface(ecran.get_size(), pygame.SRCALPHA)
        voile.fill((10, 6, 4, 165))
        ecran.blit(voile, (0, 0))

        r = self.rect
        pygame.draw.rect(ecran, (0, 0, 0), r.move(0, 6), border_radius=18)
        pygame.draw.rect(ecran, C.PANNEAU, r, border_radius=18)
        pygame.draw.rect(ecran, C.BOUTON_ACTIF, r, 2, border_radius=18)

        ancienne_zone = ecran.get_clip()
        ecran.set_clip(r.inflate(-4, -4))
        self._dessiner_entete(ecran, r)
        y = r.y + HAUTEUR_ENTETE
        for rang, equipe in enumerate(self.bilan.equipes, 1):
            if y + HAUTEUR_LIGNE > r.bottom - HAUTEUR_PIED + 10:
                break
            self._dessiner_ligne(ecran, rang, equipe, y)
            y += HAUTEUR_LIGNE
        ecran.set_clip(ancienne_zone)

        souris = pygame.mouse.get_pos()
        for bouton in self.boutons:
            bouton.dessiner(ecran, self.polices, souris)

    def _dessiner_entete(self, ecran, r):
        b = self.bilan
        titre = "Simulation arrêtée" if b.arretee_a_la_main else "Fin de la simulation"
        icone = self.icone(TypeFourmi.GUERRIERE, C.COULEURS_EQUIPES[1], 1.2)
        ecran.blit(icone, icone.get_rect(center=(r.x + MARGE + 16, r.y + 34)))
        self._texte(ecran, titre, "titre", C.OR, midleft=(r.x + MARGE + 42, r.y + 34))
        self._texte(ecran, b.raison(), "bouton", C.TEXTE, topleft=(r.x + MARGE, r.y + 60))

        prises = b.nourriture_au_depart - b.nourriture_restante
        gagnante = b.gagnante
        pastilles = [
            ("Durée", duree_lisible(b.duree), C.OR),
            ("Nourriture prise", f"{prises} / {b.nourriture_au_depart}", C.OR),
            ("Lieux encore acides", str(b.lieux_acides), C.VERT_ACIDE),
        ]
        if gagnante is not None:
            pastilles.append(("En tête", gagnante.nom, C.clair(self.couleur_de(gagnante.nid), 0.2)))
        x = r.x + MARGE
        for titre, valeur, couleur in pastilles:
            largeur = max(self.polices["gras"].size(valeur)[0], self.polices["aide"].size(titre)[0]) + 28
            pastille = pygame.Rect(x, r.y + 88, largeur, 46)
            pygame.draw.rect(ecran, C.PANNEAU_CLAIR, pastille, border_radius=10)
            self._texte(ecran, titre, "aide", C.TEXTE_DOUX, topleft=(x + 14, pastille.y + 5))
            self._texte(ecran, valeur, "gras", couleur, topleft=(x + 14, pastille.y + 21))
            x += largeur + 10

        utile = r.w - 2 * MARGE
        y = r.y + HAUTEUR_ENTETE - 20
        for titre, part in COLONNES:
            self._texte(ecran, titre, "section", C.TEXTE_DOUX, topleft=(r.x + MARGE + part * utile, y))
        pygame.draw.line(ecran, C.PANNEAU_CLAIR, (r.x + MARGE, y + 18), (r.right - MARGE, y + 18), 1)

    def _dessiner_ligne(self, ecran, rang, equipe, y):
        r = self.rect
        utile = r.w - 2 * MARGE
        colonne = lambda i: r.x + MARGE + COLONNES[i][1] * utile
        couleur = self.couleur_de(equipe.nid)
        s = equipe.stats
        milieu = y + HAUTEUR_LIGNE // 2

        if rang % 2 == 0:
            fond = pygame.Rect(r.x + 8, y, r.w - 16, HAUTEUR_LIGNE)
            pygame.draw.rect(ecran, C.melanger(C.PANNEAU, C.PANNEAU_CLAIR, 0.45), fond, border_radius=10)

        # Le rang et l'équipe
        x = colonne(0)
        pygame.draw.circle(ecran, C.sombre(couleur, 0.35), (x + 16, milieu), 16)
        pygame.draw.circle(ecran, couleur, (x + 16, milieu), 16, 3)
        self._texte(ecran, str(rang), "gras", C.TEXTE, center=(x + 16, milieu))
        self._texte(ecran, equipe.nom, "gras", C.clair(couleur, 0.25), bottomleft=(x + 42, milieu - 1))
        statut = self.polices["aide"].render(equipe.statut.upper(), True, C.NOIR)
        badge = statut.get_rect(topleft=(x + 42, milieu + 4)).inflate(14, 6)
        badge.topleft = (x + 42, milieu + 3)
        pygame.draw.rect(ecran, COULEURS_STATUTS[equipe.statut], badge, border_radius=8)
        ecran.blit(statut, statut.get_rect(center=badge.center))

        # Les fourmis : une icône par type, avec "en vie / nées"
        x = colonne(1)
        pas = (colonne(2) - colonne(1)) / len(TYPES)
        for type_fourmi in TYPES:
            nees, vivantes = s.nees[type_fourmi], equipe.vivantes[type_fourmi]
            icone = self.icone(type_fourmi, couleur if vivantes else (120, 110, 100), 0.72 * (1 + 0.15 * (POIDS[type_fourmi] - 1)))
            ecran.blit(icone, icone.get_rect(center=(x + 14, milieu)))
            texte_couleur = C.TEXTE if vivantes else C.TEXTE_INACTIF
            self._texte(ecran, f"{vivantes}/{nees}", "bouton", texte_couleur, midleft=(x + 32, milieu))
            x += pas

        # Les causes de mort
        x = colonne(2)
        self._texte(ecran, f"acide  {s.causes['acide']}", "bouton", C.VERT_ACIDE, bottomleft=(x, milieu - 1))
        self._texte(ecran, f"faim  {s.causes['faim']}", "bouton", C.TEXTE_DOUX, topleft=(x, milieu + 1))

        # La nourriture
        x = colonne(3)
        self._texte(ecran, f"réserve {equipe.reserve}", "gras", C.OR, bottomleft=(x, milieu - 1))
        detail = f"+{s.nourriture_rapportee} récoltée · +{s.nourriture_volee} volée · -{s.nourriture_perdue}"
        self._texte(ecran, detail, "aide", C.TEXTE_DOUX, topleft=(x, milieu + 3))

        # Les attaques et les extinctions
        x = colonne(4)
        self._texte(ecran, f"{s.attaques} attaques", "bouton", C.TEXTE, bottomleft=(x, milieu - 1))
        self._texte(ecran, f"{s.extinctions} éteintes", "bouton", BLEU_EAU, topleft=(x, milieu + 1))
