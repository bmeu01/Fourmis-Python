"""L'écran de statistiques : les fourmis trouvent-elles le bon chemin ?

Il a trois onglets. "Comparaison" (voir onglet_duel.py) oppose les fourmis à
Dijkstra vers une destination choisie. "Toutes les cartes" (voir
onglet_cartes.py) montre comment leur travail grandit avec la taille de la carte.
"Allers de la partie" mesure les trajets de la simulation en cours, décrits
ci-dessous.

Tout est compté en étapes : une étape, c'est un tunnel traversé. Pour l'équipe
choisie et une source de nourriture, on compare :
- les étapes vraiment faites par les exploratrices, du nid à la source, détours compris ;
- le moins d'étapes possible (un parcours en largeur, Dijkstra où chaque tunnel coûte 1) ;
- les étapes des chemins des autres algorithmes : plus court en distance (Dijkstra),
  arbre couvrant minimal (Kruskal), moins encombré, et la piste de phéromones.

L'onglet "Allers" a trois parties :
1. à gauche, les salles de nourriture, avec leur note d'efficacité ;
2. en haut à droite, quatre chiffres clés et une phrase qui les explique ;
3. en dessous, un graphique en barres (combien d'étapes pour chaque méthode)
   puis la courbe d'apprentissage : les étapes de chaque aller, l'un après l'autre.
"Voir sur la carte" dessine les chemins sur le terrain.
"""

import math

import pygame

from simulation.duel import nom_salle
from ui_pygame import couleurs as C
from ui_pygame import onglet_cartes
from ui_pygame import widgets as W
from ui_pygame.decor import couleur_equipe
from ui_pygame.onglet_duel import OngletDuel

# Une couleur par chemin, la même dans les barres, la courbe et sur la carte
COULEUR_FOURMIS = C.OR
COULEUR_PISTE = (214, 140, 255)
COULEUR_ETAPES = (120, 220, 140)
COULEUR_COURT = (236, 236, 236)
COULEUR_KRUSKAL = (92, 172, 255)
COULEUR_ENCOMBRE = (255, 138, 60)
LEGENDE = (
    ("Dernier aller des fourmis", COULEUR_FOURMIS),
    ("Piste de phéromones", COULEUR_PISTE),
    ("Moins d'étapes (largeur)", COULEUR_ETAPES),
    ("Plus court (Dijkstra)", COULEUR_COURT),
    ("Arbre minimal (Kruskal)", COULEUR_KRUSKAL),
    ("Moins encombré", COULEUR_ENCOMBRE),
)

MARGE = 22
DERNIERS_ALLERS = 20  # les moyennes et l'efficacité portent sur ces derniers allers
LARGEUR_SOURCES = 300
HAUTEUR_CARTE = 62
HAUTEUR_BARRE = 27
ROUGE, VERT = (225, 85, 60), (120, 205, 95)

_polices = {}


def grosse_police(taille):
    if taille not in _polices:
        _polices[taille] = pygame.font.SysFont("segoeui", taille, bold=True)
    return _polices[taille]


def nombre(valeur, decimales=1):
    """7.25 donne "7,3" ; 5.0 donne "5"."""
    if valeur is None:
        return "—"
    if abs(valeur - round(valeur)) < 0.05:
        return str(round(valeur))
    return f"{valeur:.{decimales}f}".replace(".", ",")


def couleur_note(part):
    return C.melanger(ROUGE, VERT, max(0.0, min(1.0, (part - 0.4) / 0.6)))


class EcranStatistiques:
    """Recouvre la carte. La simulation continue de tourner derrière."""

    def __init__(self, app):
        self.app = app  # pour le graphe, les polices et l'analyse
        self.nid = app.graph.nids[0] if app.graph.nids else None
        self.nourriture = None  # la source choisie
        self.rect = pygame.Rect(0, 0, 0, 0)
        self.onglets = []  # [(rect, nid)]
        self.lignes = []  # [(rect, nourriture)] : les cartes des sources
        self.btn_fermer = W.Bouton("Fermer", app._basculer_stats)
        self.btn_carte = W.Bouton("Voir sur la carte", self._voir_sur_la_carte, icone=W.picto_lecture)
        self.btn_carte.actif = lambda: (app.comparateur.duel is not None if app.onglet_stats == "comparaison"
                                        else app.onglet_stats == "allers" and app.analyse is not None
                                        and self.nourriture is not None)
        self.btn_onglets = [
            W.Bouton(texte, lambda o=onglet: setattr(app, "onglet_stats", o),
                     enfonce=lambda o=onglet: app.onglet_stats == o)
            for onglet, texte in (("comparaison", "Comparaison"), ("cartes", "Toutes les cartes"),
                                  ("allers", "Allers de la partie"))
        ]
        self.duel = OngletDuel(self)

    def placer(self, vue):
        self.rect = vue.inflate(-36, -36)
        self.btn_fermer.placer(self.rect.right - MARGE - 120, self.rect.y + 16, 120, 34)
        self.btn_carte.placer(self.rect.right - MARGE - 320, self.rect.y + 16, 190, 34)
        for i, bouton in enumerate(self.btn_onglets):
            bouton.placer(self.rect.x + MARGE + i * 198, self.rect.y + 58, 190, 32)

    def _voir_sur_la_carte(self):
        if self.app.onglet_stats == "comparaison":
            self.app.duel_affiche, self.app.chemins_affiches = True, None
        else:
            self.app.duel_affiche, self.app.chemins_affiches = False, (self.nid, self.nourriture)
        self.app._basculer_stats()

    # ---------- Les événements ----------

    def evenement(self, ev):
        if ev.type == pygame.KEYDOWN and ev.key in (pygame.K_ESCAPE, pygame.K_s):
            self.app._basculer_stats()
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and any(
                b.rect.collidepoint(ev.pos) for b in (self.btn_fermer, self.btn_carte, *self.btn_onglets)):
            for bouton in (self.btn_fermer, self.btn_carte, *self.btn_onglets):
                if bouton.clic(ev.pos):
                    return
        elif self.app.onglet_stats == "comparaison":
            self.duel.evenement(ev)
        elif self.app.onglet_stats == "cartes":
            return  # rien à choisir dans cet onglet
        elif ev.type == pygame.KEYDOWN and ev.key in (pygame.K_UP, pygame.K_DOWN) and self.lignes:
            sources = [n for _, n in self.lignes]
            i = sources.index(self.nourriture) if self.nourriture in sources else 0
            self.nourriture = sources[(i + (1 if ev.key == pygame.K_DOWN else -1)) % len(sources)]
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for rect, nid in self.onglets:
                if rect.collidepoint(ev.pos):
                    self.nid, self.nourriture = nid, None
                    return
            for rect, nourriture in self.lignes:
                if rect.collidepoint(ev.pos):
                    self.nourriture = nourriture
                    return

    # ---------- Le dessin ----------

    def _texte(self, ecran, texte, police, couleur, **position):
        police = grosse_police(police) if isinstance(police, int) else self.app.polices[police]
        image = police.render(texte, True, couleur)
        rect = image.get_rect(**position)
        ecran.blit(image, rect)
        return rect

    def dessiner(self, ecran):
        analyse = self.app.analyse
        r = self.rect
        fond = pygame.Surface(r.size, pygame.SRCALPHA)
        pygame.draw.rect(fond, (*C.PANNEAU, 248), fond.get_rect(), border_radius=16)
        ecran.blit(fond, r)
        pygame.draw.rect(ecran, C.BOUTON_ACTIF, r, 2, border_radius=16)

        self._texte(ecran, "Les fourmis trouvent-elles le bon chemin ?", "titre", C.OR, topleft=(r.x + MARGE, r.y + 14))
        souris = pygame.mouse.get_pos()
        for bouton in (self.btn_fermer, self.btn_carte, *self.btn_onglets):
            bouton.dessiner(ecran, self.app.polices, souris)
        if self.app.onglet_stats == "comparaison":
            self.duel.dessiner(ecran, pygame.Rect(r.x + MARGE, r.y + 102, r.w - 2 * MARGE, r.h - 102 - MARGE))
            return
        if self.app.onglet_stats == "cartes":
            onglet_cartes.dessiner(self, ecran, pygame.Rect(r.x + MARGE, r.y + 102, r.w - 2 * MARGE,
                                                           r.h - 102 - MARGE))
            return
        if analyse is None or self.nid is None:
            self._texte(ecran, "Lancez la simulation pour mesurer les trajets des fourmis.", "bouton", C.TEXTE,
                        topleft=(r.x + MARGE, r.y + 106))
            return

        y = self._dessiner_onglets(ecran, r.y + 98)
        self._texte(ecran, "Une étape = un tunnel traversé. On compte les étapes des exploratrices du nid "
                    "jusqu'à la nourriture (détours compris) et on les compare au meilleur chemin possible.",
                    "aide", C.TEXTE_DOUX, topleft=(r.x + MARGE, y + 10))
        haut = y + 36
        comparaisons = sorted(analyse.comparaisons[self.nid], key=lambda c: -c.nombre_trajets)
        if self.nourriture not in [c.nourriture for c in comparaisons]:
            self.nourriture = None
        if self.nourriture is None and comparaisons:
            self.nourriture = comparaisons[0].nourriture
        gauche = pygame.Rect(r.x + MARGE, haut, LARGEUR_SOURCES, r.bottom - MARGE - haut)
        self._dessiner_sources(ecran, analyse, comparaisons, gauche)
        droite = pygame.Rect(gauche.right + 18, haut, r.right - MARGE - gauche.right - 18, gauche.h)
        choisie = next((c for c in comparaisons if c.nourriture is self.nourriture), None)
        if choisie is None:
            self._texte(ecran, "Aucune nourriture sur cette carte.", "bouton", C.TEXTE_DOUX,
                        center=droite.center)
            return
        y = self._dessiner_chiffres(ecran, analyse, choisie, droite)
        y = self._dessiner_barres(ecran, choisie, pygame.Rect(droite.x, y + 10, droite.w, 0))
        courbe = pygame.Rect(droite.x, y + 12, droite.w, droite.bottom - y - 12)
        if courbe.h > 110:
            self._dessiner_courbe(ecran, choisie, courbe)

    def _dessiner_onglets(self, ecran, y):
        self.onglets = []
        x = self.rect.x + MARGE
        for nid in self.app.graph.nids:
            couleur = couleur_equipe(self.app.graph, nid)
            largeur = self.app.polices["gras"].size(nid.nom_equipe)[0] + 46
            rect = pygame.Rect(x, y, largeur, 34)
            choisi = nid is self.nid
            pygame.draw.rect(ecran, C.sombre(couleur, 0.45) if choisi else C.PANNEAU_CLAIR, rect, border_radius=10)
            if choisi:
                pygame.draw.rect(ecran, couleur, rect, 2, border_radius=10)
            pygame.draw.circle(ecran, couleur, (x + 17, rect.centery), 7)
            self._texte(ecran, nid.nom_equipe, "gras", C.TEXTE if choisi else C.TEXTE_DOUX, midleft=(x + 32, rect.centery))
            self.onglets.append((rect, nid))
            x += largeur + 8
        return y + 34

    # ---------- 1. Les sources ----------

    def _dessiner_sources(self, ecran, analyse, comparaisons, zone):
        self._texte(ecran, "SALLES DE NOURRITURE", "section", C.TEXTE_DOUX, topleft=(zone.x, zone.y))
        self._texte(ecran, "↑ ↓ ou clic pour choisir", "aide", C.TEXTE_INACTIF, topright=(zone.right, zone.y + 1))
        y = zone.y + 22
        self.lignes = []
        souris = pygame.mouse.get_pos()
        for rang, c in enumerate(comparaisons):
            if y + HAUTEUR_CARTE > zone.bottom:
                reste = len(comparaisons) - rang
                self._texte(ecran, f"+ {reste} autre{'s' if reste > 1 else ''}", "aide", C.TEXTE_INACTIF,
                            topleft=(zone.x + 4, y))
                break
            carte = pygame.Rect(zone.x, y, zone.w, HAUTEUR_CARTE - 8)
            choisie = c.nourriture is self.nourriture
            fond = C.melanger(C.PANNEAU, C.BOUTON_ACTIF, 0.28) if choisie else C.PANNEAU_CLAIR
            if not choisie and carte.collidepoint(souris):
                fond = C.melanger(C.PANNEAU_CLAIR, C.BOUTON_ACTIF, 0.12)
            pygame.draw.rect(ecran, fond, carte, border_radius=10)
            if choisie:
                pygame.draw.rect(ecran, C.OR, carte, 2, border_radius=10)
            self.lignes.append((carte, c.nourriture))
            actif = C.TEXTE if c.nombre_trajets else C.TEXTE_INACTIF
            self._texte(ecran, nom_salle(self.app.graph, c.nourriture), "gras", actif, topleft=(carte.x + 12, carte.y + 7))
            self._texte(ecran, f"reste {c.nourriture.quantite}", "aide", C.TEXTE_DOUX,
                        topleft=(carte.x + 128, carte.y + 10))
            if c.nombre_trajets:
                details = f"{c.nombre_trajets} allers  ·  {nombre(c.moyenne('etapes', DERNIERS_ALLERS))} étapes en moyenne"
            else:
                details = "pas encore atteinte"
            self._texte(ecran, details, "aide", C.TEXTE_DOUX if c.nombre_trajets else C.TEXTE_INACTIF,
                        topleft=(carte.x + 12, carte.y + 31))
            note = c.efficacite_etapes(DERNIERS_ALLERS)
            if note is not None:
                pastille = pygame.Rect(0, 0, 58, 26)
                pastille.midright = (carte.right - 10, carte.centery)
                pygame.draw.rect(ecran, C.sombre(couleur_note(note), 0.25), pastille, border_radius=13)
                self._texte(ecran, f"{note * 100:.0f} %", "gras", C.NOIR, center=pastille.center)
            y += HAUTEUR_CARTE

    # ---------- 2. Les chiffres clés ----------

    def _dessiner_chiffres(self, ecran, analyse, c, zone):
        nom = nom_salle(self.app.graph, c.nourriture)
        self._texte(ecran, f"{self.nid.nom_equipe} : du nid à {nom}", "gras", C.TEXTE, topleft=(zone.x, zone.y))
        faites = c.moyenne("etapes", DERNIERS_ALLERS)
        minimum = c.moins_etapes.etapes if c.moins_etapes is not None else None
        note = c.efficacite_etapes(DERNIERS_ALLERS)
        meilleur = min((t.etapes for t in c.trajets), default=None)
        cases = (
            ("Étapes des fourmis", nombre(faites), f"moyenne des {DERNIERS_ALLERS} derniers allers", COULEUR_FOURMIS),
            ("Le moins possible", nombre(minimum), "chemin avec le moins de tunnels", COULEUR_ETAPES),
            ("Efficacité", "—" if note is None else f"{note * 100:.0f} %", "100 % = aucune étape de trop",
             C.TEXTE if note is None else couleur_note(note)),
            ("Allers mesurés", str(c.nombre_trajets), f"meilleur aller : {nombre(meilleur)} étapes", C.TEXTE),
        )
        y = zone.y + 26
        largeur = (zone.w - 3 * 10) / 4
        for i, (titre, valeur, legende, couleur) in enumerate(cases):
            case = pygame.Rect(zone.x + i * (largeur + 10), y, largeur, 92)
            pygame.draw.rect(ecran, C.PANNEAU_CLAIR, case, border_radius=12)
            self._texte(ecran, titre.upper(), "section", C.TEXTE_DOUX, topleft=(case.x + 14, case.y + 9))
            self._texte(ecran, valeur, 34, couleur, topleft=(case.x + 12, case.y + 24))
            self._texte(ecran, legende, "aide", C.TEXTE_INACTIF, topleft=(case.x + 14, case.y + 69))
        y += 92 + 10
        # La phrase qui dit tout
        if faites is None:
            phrase = "Aucune exploratrice n'a encore atteint cette salle : pas encore de mesure."
        elif minimum is None:
            phrase = "Cette salle n'est reliée au nid par aucun chemin."
        elif faites - minimum < 0.3:
            phrase = f"Les fourmis prennent déjà un chemin parmi les plus directs : {nombre(faites)} étapes, " \
                     f"le minimum est {minimum}."
        else:
            phrase = f"En moyenne, une exploratrice fait {nombre(faites - minimum)} étape(s) de trop par aller " \
                     f"({nombre(faites)} au lieu de {minimum}) : ce sont ses détours et ses hésitations."
        self._texte(ecran, phrase, "bouton", C.TEXTE, topleft=(zone.x, y))
        return y + 24

    # ---------- 3. Les barres ----------

    def _dessiner_barres(self, ecran, c, zone):
        self._texte(ecran, "COMBIEN D'ÉTAPES POUR ALLER DU NID À LA NOURRITURE ?", "section", C.TEXTE_DOUX,
                    topleft=(zone.x, zone.y))
        lignes = [
            ("Fourmis : moyenne des derniers allers", c.moyenne("etapes", DERNIERS_ALLERS), None, COULEUR_FOURMIS,
             "détours compris"),
            ("Fourmis : sans les boucles", c.moyenne("etapes_chemin", DERNIERS_ALLERS),
             c.moyenne("longueur", DERNIERS_ALLERS), C.clair(COULEUR_FOURMIS, 0.45), "le chemin qu'elles retiennent"),
            ("Piste de phéromones", *self._mesures(c.piste), COULEUR_PISTE, "en suivant l'odeur la plus forte"),
            ("Moins d'étapes (largeur)", *self._mesures(c.moins_etapes), COULEUR_ETAPES, "la référence"),
            ("Plus court en distance (Dijkstra)", *self._mesures(c.plus_court), COULEUR_COURT, ""),
            ("Arbre couvrant minimal (Kruskal)", *self._mesures(c.kruskal), COULEUR_KRUSKAL, ""),
            ("Moins encombré (Dijkstra)", *self._mesures(c.moins_encombre), COULEUR_ENCOMBRE, "celui des voleuses"),
        ]
        if not c.trajets:
            lignes = lignes[2:]
        valeurs = [v for _, v, _, _, _ in lignes if v is not None]
        maximum = max(valeurs + [1])
        etiquettes = 250
        x0 = zone.x + etiquettes
        place = zone.w - etiquettes - 330
        y = zone.y + 22
        for texte, valeur, longueur, couleur, note in lignes:
            milieu = y + HAUTEUR_BARRE // 2
            self._texte(ecran, texte, "bouton", C.TEXTE, midleft=(zone.x, milieu))
            fond = pygame.Rect(x0, milieu - 8, place, 16)
            pygame.draw.rect(ecran, C.melanger(C.PANNEAU, (0, 0, 0), 0.3), fond, border_radius=8)
            if valeur is None:
                self._texte(ecran, "pas de chemin", "aide", C.TEXTE_INACTIF, midleft=(x0 + 10, milieu))
            else:
                barre = pygame.Rect(x0, milieu - 8, max(8, place * valeur / maximum), 16)
                pygame.draw.rect(ecran, couleur, barre, border_radius=8)
                rect = self._texte(ecran, f"{nombre(valeur)} étapes", "gras", couleur, midleft=(fond.right + 10, milieu))
                morceaux = ([f"longueur {longueur:.0f}"] if longueur is not None else []) + ([note] if note else [])
                self._texte(ecran, "  ·  ".join(morceaux), "aide", C.TEXTE_INACTIF, midleft=(rect.right + 8, milieu + 1))
            y += HAUTEUR_BARRE
        return y

    @staticmethod
    def _mesures(chemin):
        if chemin is None:
            return None, None
        return chemin.etapes, chemin.longueur

    # ---------- 4. La courbe d'apprentissage ----------

    def _dessiner_courbe(self, ecran, c, zone):
        pygame.draw.rect(ecran, C.melanger(C.PANNEAU, (0, 0, 0), 0.3), zone, border_radius=12)
        self._texte(ecran, "Les fourmis apprennent-elles ? Les étapes de chaque aller, du premier au dernier",
                    "gras", C.TEXTE, topleft=(zone.x + 14, zone.y + 10))
        x = zone.right - 14
        for texte, couleur in reversed((("un aller", C.sombre(COULEUR_FOURMIS, 0.1)),
                                        ("moyenne sur 10 allers", C.clair(COULEUR_FOURMIS, 0.5)),
                                        ("le moins possible", COULEUR_ETAPES))):
            rect = self._texte(ecran, texte, "aide", C.TEXTE_DOUX, topright=(x, zone.y + 36))
            pygame.draw.line(ecran, couleur, (rect.x - 22, rect.centery), (rect.x - 6, rect.centery), 3)
            x = rect.x - 34

        trace = pygame.Rect(zone.x + 46, zone.y + 58, zone.w - 64, zone.h - 82)
        trajets = c.trajets
        minimum = c.moins_etapes.etapes if c.moins_etapes is not None else None
        # Quelques allers très longs écraseraient la courbe : l'axe s'arrête au-dessus
        # de 90 % des allers, les autres sont posés en haut avec une flèche.
        valeurs = sorted(t.etapes for t in trajets)
        courant = valeurs[int(0.9 * (len(valeurs) - 1))] if valeurs else 0
        haut = math.ceil(max(courant * 1.3, (minimum or 0) * 1.5, 4))
        y_de = lambda valeur: trace.bottom - min(valeur, haut) / haut * trace.h

        graduation = max(1, math.ceil(haut / 5))
        for valeur in range(0, haut + 1, graduation):
            y = y_de(valeur)
            pygame.draw.line(ecran, C.PANNEAU_CLAIR, (trace.x, y), (trace.right, y), 1)
            self._texte(ecran, str(valeur), "aide", C.TEXTE_INACTIF, midright=(trace.x - 8, y))
        self._texte(ecran, "étapes", "aide", C.TEXTE_INACTIF, topleft=(zone.x + 14, zone.y + 36))
        self._texte(ecran, f"allers successifs → ({len(trajets)})", "aide", C.TEXTE_INACTIF,
                    topright=(trace.right, trace.bottom + 4))
        if minimum is not None:
            y = y_de(minimum)
            for x in range(trace.x, trace.right, 14):  # en pointillés
                pygame.draw.line(ecran, COULEUR_ETAPES, (x, y), (min(x + 8, trace.right), y), 2)
        if not trajets:
            self._texte(ecran, "Aucun aller pour l'instant", "bouton", C.TEXTE_DOUX, center=trace.center)
            return

        pas = trace.w / max(1, len(trajets) - 1)
        x_de = lambda i: trace.x + i * pas if len(trajets) > 1 else trace.centerx
        for i, t in enumerate(trajets):
            x, y = x_de(i), y_de(t.etapes)
            if t.etapes > haut:  # hors de l'échelle
                pygame.draw.polygon(ecran, C.sombre(COULEUR_FOURMIS, 0.1), [(x - 5, y + 4), (x + 5, y + 4), (x, y - 5)])
                self._texte(ecran, str(t.etapes), "aide", C.TEXTE_DOUX, midbottom=(x, y - 6))
            else:
                pygame.draw.circle(ecran, C.sombre(COULEUR_FOURMIS, 0.1), (x, y), 3)
        if len(trajets) >= 2:  # la moyenne glissante montre la tendance
            points = []
            for i in range(len(trajets)):
                fenetre = trajets[max(0, i - 9): i + 1]
                points.append((x_de(i), y_de(sum(t.etapes for t in fenetre) / len(fenetre))))
            pygame.draw.lines(ecran, C.clair(COULEUR_FOURMIS, 0.5), False, points, 3)


def dessiner_chemins(ecran, camera, positions, chemins):
    """Dessine sur la carte des chemins côte à côte : [(Chemin, couleur), ...]."""
    z = camera.zoom
    for rang, (chemin, couleur) in enumerate(chemins):
        if chemin is None or len(chemin.noeuds) < 2:
            continue
        decalage = (rang - (len(chemins) - 1) / 2) * 4.5 * z  # les chemins ne se cachent pas
        points = []
        for a, b in zip(chemin.noeuds, chemin.noeuds[1:]):
            (x1, y1), (x2, y2) = camera.ecran(positions[a]), camera.ecran(positions[b])
            longueur = math.dist((x1, y1), (x2, y2)) or 1
            nx, ny = -(y2 - y1) / longueur * decalage, (x2 - x1) / longueur * decalage
            points += [(x1 + nx, y1 + ny), (x2 + nx, y2 + ny)]
        largeur = max(2, round(4 * z))
        pygame.draw.lines(ecran, C.NOIR, False, points, largeur + 3)
        pygame.draw.lines(ecran, couleur, False, points, largeur)


def dessiner_legende(ecran, polices, vue, titre, lignes=LEGENDE):
    """La légende des chemins affichés, en haut à droite de la carte."""
    largeur, hauteur = 250, 40 + 22 * len(lignes) + 22
    rect = pygame.Rect(vue.right - largeur - 16, vue.y + 16, largeur, hauteur)
    fond = pygame.Surface(rect.size, pygame.SRCALPHA)
    pygame.draw.rect(fond, (20, 14, 10, 215), fond.get_rect(), border_radius=12)
    ecran.blit(fond, rect)
    image = polices["gras"].render(titre, True, C.OR)
    ecran.blit(image, (rect.x + 14, rect.y + 10))
    y = rect.y + 40
    for texte, couleur in lignes:
        pygame.draw.line(ecran, couleur, (rect.x + 14, y + 8), (rect.x + 40, y + 8), 4)
        ecran.blit(polices["aide"].render(texte, True, C.TEXTE), (rect.x + 50, y))
        y += 22
    ecran.blit(polices["aide"].render("V : cacher les chemins", True, C.TEXTE_INACTIF), (rect.x + 14, y + 2))
