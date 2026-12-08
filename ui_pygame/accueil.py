"""L'écran d'accueil : on choisit la carte avant de lancer la fourmilière.

Chaque fichier JSON du dossier "data" devient une carte avec sa miniature, sa
description et les effectifs de fourmis conseillés (son "preset").
"""

import importlib.util
import math
from pathlib import Path

import pygame

from model.chargement import infos_carte
from model.enums import TypeFourmi
from ui_pygame import couleurs as C
from ui_pygame.sprites import Etat, MemoireSprites, echelle_de

DOSSIER_CARTES = Path(__file__).parent.parent / "data"
LARGEUR_CARTE, HAUTEUR_CARTE = 390, 400
HAUTEUR_MINIATURE = 210
ECART = 26
IMAGES_PAR_SECONDE = 60
# L'ordre d'affichage du preset : (clé du JSON, type, poids pour l'icône)
TYPES_PRESET = (
    ("exploratrices", TypeFourmi.EXPLORATRICE, 1),
    ("pompiers", TypeFourmi.POMPIER, 3),
    ("guerrieres", TypeFourmi.GUERRIERE, 2),
    ("voleuses", TypeFourmi.VOLEUSE, 1.5),
)


def lister_cartes():
    """Les cartes du dossier data, la plus grande d'abord."""
    cartes = []
    for chemin in sorted(DOSSIER_CARTES.glob("*.json")):
        try:
            cartes.append(infos_carte(chemin))
        except (KeyError, ValueError) as erreur:
            print(f"Carte ignorée ({chemin.name}) : {erreur}")
    return sorted(cartes, key=lambda c: -c["noeuds"])


def couper_lignes(texte, police, largeur):
    """Coupe un texte en lignes qui tiennent dans "largeur" pixels."""
    lignes, ligne = [], ""
    for mot in texte.split():
        essai = f"{ligne} {mot}".strip()
        if police.size(essai)[0] <= largeur:
            ligne = essai
        else:
            lignes.append(ligne)
            ligne = mot
    if ligne:
        lignes.append(ligne)
    return lignes


def dessiner_miniature(donnees, taille):
    """Une petite vue de la carte : galeries, marécages, nourriture et nids."""
    image = pygame.Surface(taille)
    image.fill(C.sombre(C.SOL, 0.25))
    noeuds = {n["id"]: n for n in donnees["noeuds"]}
    xs = [n["x"] for n in noeuds.values()]
    ys = [n["y"] for n in noeuds.values()]
    marge = 18
    echelle = min((taille[0] - 2 * marge) / max(1, max(xs) - min(xs)), (taille[1] - 2 * marge) / max(1, max(ys) - min(ys)))
    dx = (taille[0] - (max(xs) - min(xs)) * echelle) / 2
    dy = (taille[1] - (max(ys) - min(ys)) * echelle) / 2
    point = lambda n: (dx + (n["x"] - min(xs)) * echelle, dy + (n["y"] - min(ys)) * echelle)

    for zone in donnees.get("zones", []):
        for i in zone["noeuds"]:
            pygame.draw.circle(image, C.COULEURS_EAU[0][1], point(noeuds[i]), max(4, 62 * echelle))
    for a in donnees["aretes"]:
        couleur = C.PETALES[0] if a["accessibilite"] == "FLEURI" else C.FOND_GALERIE
        pygame.draw.line(image, couleur, point(noeuds[a["depart"]]), point(noeuds[a["arrive"]]), 2)
    equipe = 0
    for n in noeuds.values():
        p = point(n)
        if n["type_salle"] == "NID":
            couleur = C.COULEURS_EQUIPES[equipe % len(C.COULEURS_EQUIPES)]
            equipe += 1
            pygame.draw.circle(image, C.NOIR, p, 8)
            pygame.draw.circle(image, couleur, p, 6)
        elif n["type_salle"] == "NOURRITURE":
            pygame.draw.circle(image, C.GRAINE_FONCE, p, 5)
            pygame.draw.circle(image, C.GRAINE, p, 4)
        else:
            couleur = C.PETALES[0] if n["accessibilite"] == "FLEURI" else C.FOND_SALLE_CENTRE
            pygame.draw.circle(image, couleur, p, 2.5)
    return image


def panda3d_installe():
    """Vrai si tout ce qu'il faut pour la vue 3D est installé (sans le charger : c'est long)."""
    return all(importlib.util.find_spec(nom) is not None for nom in ("panda3d", "simplepbr", "numpy"))


class Accueil:
    def __init__(self, ecran, polices, terre, avec_3d=False, vue3d=None):
        self.ecran = ecran
        self.polices = polices
        self.terre = terre  # le motif de terre de la fenêtre principale
        self.sprites = MemoireSprites()
        self.cartes = lister_cartes()
        self.miniatures = {}
        self.rects = []  # [(rect, carte)]
        self.horloge = pygame.time.Clock()
        self.panda3d = panda3d_installe()
        self.avec_3d = avec_3d and self.panda3d  # la case "Ouvrir aussi la vue 3D"
        self.rect_3d = pygame.Rect(0, 0, 0, 0)
        self.vue3d = vue3d  # la fenêtre 3D de la carte précédente, restée ouverte

    def _garder_3d(self):
        """Fait vivre la fenêtre 3D restée ouverte, ou la ferme si on n'en veut plus."""
        if self.vue3d is None:
            return
        if self.vue3d.fermee:  # fermée avec sa croix
            self.avec_3d = False
        if self.avec_3d:
            self.vue3d.patienter()
        else:
            self.vue3d.fermer()
            self.vue3d = None

    def choisir(self):
        """Affiche les cartes jusqu'au choix. Renvoie les infos de la carte, ou None."""
        pygame.display.set_caption("Fourmilière : choisir une carte")
        temps = 0.0
        while True:
            temps += self.horloge.tick(IMAGES_PAR_SECONDE) / 1000
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    return None
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                    return None
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_d:
                    self._basculer_3d()
                if ev.type == pygame.KEYDOWN and pygame.K_1 <= ev.key <= pygame.K_9:
                    numero = ev.key - pygame.K_1
                    if numero < len(self.cartes):
                        return self.cartes[numero]
                if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                    if self.rect_3d.collidepoint(ev.pos):
                        self._basculer_3d()
                    for rect, carte in self.rects:
                        if rect.collidepoint(ev.pos):
                            return carte
            self._dessiner(temps)
            pygame.display.flip()
            self._garder_3d()

    def _basculer_3d(self):
        if self.panda3d:
            self.avec_3d = not self.avec_3d

    # ---------- Le dessin ----------

    def _icone(self, type_fourmi, couleur, echelle, angle=0.0):
        return self.sprites.image(Etat(type_fourmi, couleur, 1, 0), echelle, angle)

    def _dessiner(self, temps):
        ecran = self.ecran
        largeur, hauteur = ecran.get_size()
        taille = self.terre.get_width()
        for x in range(0, largeur, taille):
            for y in range(0, hauteur, taille):
                ecran.blit(self.terre, (x, y))
        voile = pygame.Surface((largeur, hauteur), pygame.SRCALPHA)
        voile.fill((12, 8, 5, 150))
        ecran.blit(voile, (0, 0))

        # Le titre, entre deux fourmis qui se font face
        titre = self.polices["grand"].render("Fourmilière", True, C.OR)
        haut_titre = max(74, (hauteur - HAUTEUR_CARTE) // 2 - 110)
        rect_titre = titre.get_rect(center=(largeur // 2, haut_titre))
        ecran.blit(titre, rect_titre)
        for cote, type_fourmi, angle in ((-1, TypeFourmi.GUERRIERE, 0.0), (1, TypeFourmi.POMPIER, math.pi)):
            icone = self._icone(type_fourmi, C.COULEURS_EQUIPES[0 if cote < 0 else 1], 1.9, angle)
            ecran.blit(icone, icone.get_rect(center=(rect_titre.centerx + cote * (rect_titre.w // 2 + 56), haut_titre + 2)))
        sous_titre = self.polices["bouton"].render("Choisissez une carte pour commencer", True, C.TEXTE_DOUX)
        ecran.blit(sous_titre, sous_titre.get_rect(center=(largeur // 2, haut_titre + 50)))

        # Les cartes, centrées, sur une ou plusieurs rangées
        par_rangee = max(1, min(len(self.cartes), (largeur - 40) // (LARGEUR_CARTE + ECART)))
        rangees = math.ceil(len(self.cartes) / par_rangee)
        haut = max(170, (hauteur - rangees * (HAUTEUR_CARTE + ECART)) // 2 + 40)
        self.rects = []
        souris = pygame.mouse.get_pos()
        for i, carte in enumerate(self.cartes):
            rangee, colonne = divmod(i, par_rangee)
            dans_rangee = min(par_rangee, len(self.cartes) - rangee * par_rangee)
            debut = (largeur - dans_rangee * LARGEUR_CARTE - (dans_rangee - 1) * ECART) // 2
            rect = pygame.Rect(debut + colonne * (LARGEUR_CARTE + ECART), haut + rangee * (HAUTEUR_CARTE + ECART),
                               LARGEUR_CARTE, HAUTEUR_CARTE)
            survol = rect.collidepoint(souris)
            if survol:
                rect = rect.move(0, -4)
            self._dessiner_carte(ecran, carte, rect, survol, i + 1)
            self.rects.append((rect, carte))

        bas_cartes = haut + rangees * (HAUTEUR_CARTE + ECART)
        self._dessiner_case_3d(ecran, (largeur // 2, min(hauteur - 58, bas_cartes + 34)), souris)

        aide = "Cliquez sur une carte (ou tapez son numéro)    ·    D : vue 3D    ·    Échap : quitter"
        image = self.polices["aide"].render(aide, True, C.TEXTE_INACTIF)
        ecran.blit(image, image.get_rect(midbottom=(largeur // 2, hauteur - 16)))

    def _dessiner_case_3d(self, ecran, centre, souris):
        """La case à cocher "Ouvrir aussi la vue 3D", grisée si Panda3D manque."""
        texte = "Ouvrir aussi la vue 3D (Panda3D)"
        if not self.panda3d:
            texte += "  —  à installer : pip install panda3d"
        image = self.polices["bouton"].render(texte, True, C.TEXTE if self.panda3d else C.TEXTE_INACTIF)
        case = pygame.Rect(0, 0, 24, 24)
        total = case.w + 12 + image.get_width()
        case.midleft = (centre[0] - total // 2, centre[1])
        self.rect_3d = pygame.Rect(case.x - 8, case.y - 8, total + 16, case.h + 16)
        survol = self.panda3d and self.rect_3d.collidepoint(souris)
        fond = pygame.Surface(self.rect_3d.size, pygame.SRCALPHA)
        pygame.draw.rect(fond, (*C.PANNEAU, 225), fond.get_rect(), border_radius=12)
        ecran.blit(fond, self.rect_3d)
        if survol:
            pygame.draw.rect(ecran, C.OR, self.rect_3d, 2, border_radius=12)
        pygame.draw.rect(ecran, C.BOUTON_ACTIF if self.avec_3d else C.BOUTON_INACTIF, case, border_radius=5)
        pygame.draw.rect(ecran, C.OR if survol else C.PANNEAU_CLAIR, case, 2, border_radius=5)
        if self.avec_3d:  # la coche
            pygame.draw.lines(ecran, C.TEXTE, False, [(case.x + 5, case.centery), (case.x + 10, case.bottom - 6),
                                                       (case.right - 5, case.y + 6)], 3)
        ecran.blit(image, image.get_rect(midleft=(case.right + 12, case.centery)))

    def _dessiner_carte(self, ecran, carte, rect, survol, numero):
        pygame.draw.rect(ecran, (0, 0, 0), rect.move(0, 7), border_radius=16)
        pygame.draw.rect(ecran, C.PANNEAU, rect, border_radius=16)
        pygame.draw.rect(ecran, C.OR if survol else C.PANNEAU_CLAIR, rect, 3 if survol else 2, border_radius=16)

        cle = carte["chemin"]
        if cle not in self.miniatures:
            self.miniatures[cle] = dessiner_miniature(carte["donnees"], (rect.w - 24, HAUTEUR_MINIATURE))
        miniature = self.miniatures[cle]
        ecran.blit(miniature, (rect.x + 12, rect.y + 12))
        pygame.draw.rect(ecran, C.NOIR, (rect.x + 12, rect.y + 12, *miniature.get_size()), 2, border_radius=4)

        numero_image = self.polices["gras"].render(str(numero), True, C.NOIR)
        pastille = numero_image.get_rect(topleft=(rect.x + 20, rect.y + 20)).inflate(14, 6)
        pastille.topleft = (rect.x + 20, rect.y + 20)
        pygame.draw.rect(ecran, C.OR, pastille, border_radius=9)
        ecran.blit(numero_image, numero_image.get_rect(center=pastille.center))

        y = rect.y + HAUTEUR_MINIATURE + 22
        nom = self.polices["titre"].render(carte["nom"], True, C.OR if survol else C.TEXTE)
        ecran.blit(nom, (rect.x + 18, y))
        y += 36
        details = (f"{carte['noeuds']} salles · {carte['aretes']} galeries · {carte['equipes']} équipe"
                   f"{'s' if carte['equipes'] > 1 else ''} · {carte['marecages']} marécage{'s' if carte['marecages'] > 1 else ''}")
        ecran.blit(self.polices["aide"].render(details, True, C.TEXTE_DOUX), (rect.x + 18, y))
        y += 20
        for ligne in couper_lignes(carte["description"], self.polices["aide"], rect.w - 36)[:3]:
            ecran.blit(self.polices["aide"].render(ligne, True, C.TEXTE), (rect.x + 18, y))
            y += 17

        # Le preset : les fourmis conseillées par nid
        bas = rect.bottom - 34
        ecran.blit(self.polices["section"].render("PRESET PAR NID", True, C.TEXTE_DOUX), (rect.x + 18, bas - 22))
        x = rect.x + 18
        for cle_preset, type_fourmi, poid in TYPES_PRESET:
            icone = self._icone(type_fourmi, C.COULEURS_EQUIPES[0], echelle_de(poid, 0.8))
            ecran.blit(icone, icone.get_rect(midleft=(x, bas + 10)))
            nombre = self.polices["gras"].render(str(carte["preset"][cle_preset]), True, C.OR)
            ecran.blit(nombre, nombre.get_rect(midleft=(x + icone.get_width() + 4, bas + 10)))
            x += icone.get_width() + nombre.get_width() + 22
