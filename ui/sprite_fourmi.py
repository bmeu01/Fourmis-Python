"""Le dessin d'une fourmi vue de dessus, tournée dans le sens de sa marche."""

import math

from model.enums import TypeFourmi

MORTE = "#696969"
BLANC = "#FFFFFF"

# La taille suit le poids : chaque unité de poids en plus grandit la fourmi de 15 %.
# Exploratrice (1) : x1, voleuse (1,5) : x1,08, guerrière (2) : x1,15, pompier (3) : x1,3
CROISSANCE_PAR_POIDS = 0.15
# Point sur l'abdomen qui montre le métier : (couleur, contour)
INSIGNES = {
    TypeFourmi.POMPIER: ("#1E90FF", "#FFFFFF"),  # réserve d'eau
    TypeFourmi.GUERRIERE: ("#ADFF2F", "#000000"),  # réserve d'acide
    TypeFourmi.VOLEUSE: ("#FF8C00", "#000000"),  # sac du butin
}
RAYON_INSIGNE = 2.6
MIETTE = "#32CD32"  # la nourriture tenue dans la bouche, verte comme sa source
CONTOUR_MIETTE = "#FFFFFF"
# Une fourmi intoxiquée vire au vert. Le contour clair la détache du nuage d'acide.
CORPS_INTOXIQUE = "#4FE33D"
MORTE_EMPOISONNEE = "#2E7D1E"  # vert sombre : morte à cause de l'acide
CONTOUR_INTOXIQUE = "#E4FF9A"
BULLE = "#E4FF9A"
SEUIL_BULLES = 0.15  # intoxication à partir de laquelle des bulles montent
NIVEAUX_COULEUR = 5  # nombre de teintes entre la bonne santé et la mort
POSITION_MIETTE = 10.5  # distance entre le milieu de la fourmi et la miette
RAYON_MIETTE = 3.2

# Les coordonnées ci-dessous décrivent une fourmi tournée vers la droite.
# Le point (0, 0) est son milieu.

# Les trois parties du corps : (centre x, rayon x, rayon y)
PARTIES = [
    (-6.5, 5.0, 3.6),  # abdomen
    (0.0, 2.8, 1.8),  # thorax
    (4.8, 2.8, 2.6),  # tête
]

# Les trois pattes d'un côté : (attache, genou, pied)
PATTES = [
    ((1.5, 1), (4.0, 5.0), (7.5, 7.0)),  # avant
    ((0.0, 1), (0.0, 5.5), (-1.0, 8.5)),  # milieu
    ((-1.5, 1), (-4.5, 5.0), (-9.0, 7.5)),  # arrière
]

ANTENNE = ((6.5, 1.0), (9.5, 3.5), (12.5, 3.0))

AMPLITUDE_PAS = 2.2  # distance dont un pied avance ou recule
COTES = (-1, 1)  # chaque patte et chaque antenne existe des deux côtés


def melanger(couleur_a, couleur_b, part):
    """Renvoie une couleur entre les deux. "part" vaut 0 pour a et 1 pour b."""
    canaux = []
    for i in (1, 3, 5):  # position du rouge, du vert et du bleu dans "#RRVVBB"
        a, b = int(couleur_a[i : i + 2], 16), int(couleur_b[i : i + 2], 16)
        canaux.append(round(a + (b - a) * part))
    return "#{:02X}{:02X}{:02X}".format(*canaux)


class SpriteFourmi:
    """Crée les formes d'une fourmi une seule fois puis les déplace."""

    def __init__(self, canvas, numero, couleur, type_fourmi, poid=1):
        self.canvas = canvas
        self.numero = numero  # fixe la file et le rythme de cette fourmi
        self.couleur = couleur  # la couleur de son équipe
        self.echelle = 1 + CROISSANCE_PAR_POIDS * (poid - 1)
        self.couleurs = None  # (vivante, teinte) actuellement à l'écran

        # L'ordre de création compte : le corps passe par-dessus les pattes
        self.pattes = [self._creer_trait() for _ in range(2 * len(PATTES))]
        self.antennes = [self._creer_trait() for _ in COTES]
        self.corps = [
            canvas.create_polygon(0, 0, 0, 0, 0, 0, smooth=True, tags="fourmi")
            for _ in PARTIES
        ]
        # L'insigne reste caché pour une exploratrice
        fond, bord = INSIGNES.get(type_fourmi, (MORTE, MORTE))
        self.a_un_insigne = type_fourmi in INSIGNES
        self.insigne = canvas.create_oval(
            0, 0, 0, 0, fill=fond, outline=bord, state="hidden", tags="fourmi"
        )
        # La miette est créée en dernier pour passer devant la tête
        self.miette = canvas.create_oval(
            0, 0, 0, 0, fill=MIETTE, outline=CONTOUR_MIETTE, state="hidden", tags="fourmi"
        )
        self.bulles = [
            canvas.create_oval(0, 0, 0, 0, outline=BULLE, state="hidden", tags="fourmi")
            for _ in range(2)
        ]

    def effacer(self):
        """Retire du canvas toutes les formes de cette fourmi."""
        formes = self.pattes + self.antennes + self.corps + self.bulles
        self.canvas.delete(self.insigne, self.miette, *formes)

    def _creer_trait(self):
        return self.canvas.create_line(0, 0, 0, 0, width=1, tags="fourmi")

    def placer(
        self,
        x,
        y,
        angle,
        phase,
        vivante,
        porte_nourriture=False,
        intoxication=0.0,
        temps=0,
        insigne_visible=True,
    ):
        """Dessine la fourmi au point (x, y).

        "angle" donne sa direction en radians. "phase" fait bouger les pattes.
        "temps" fait monter les bulles d'une fourmi intoxiquée.
        """
        self._placer_pattes(x, y, angle, phase)
        self._placer_antennes(x, y, angle)
        self._placer_corps(x, y, angle)
        self._placer_insigne(x, y, angle, insigne_visible and self.a_un_insigne)
        self._placer_miette(x, y, angle, porte_nourriture)
        self._placer_bulles(x, y, vivante, intoxication, temps)

        # Changer les couleurs coûte du temps : le faire seulement si nécessaire
        couleurs = (vivante, round(intoxication * NIVEAUX_COULEUR))
        if couleurs != self.couleurs:
            self._colorer(*couleurs)

    def _deplacer_forme(self, forme, points, x, y, angle):
        """Tourne les points de "angle", les pose en (x, y) puis déplace la forme."""
        cos, sin = math.cos(angle), math.sin(angle)
        coords = []
        for px, py in points:
            px, py = px * self.echelle, py * self.echelle
            coords.append(x + px * cos - py * sin)
            coords.append(y + px * sin + py * cos)
        self.canvas.coords(forme, *coords)

    def _placer_pattes(self, x, y, angle, phase):
        traits = iter(self.pattes)  # donne les traits un par un
        for cote in COTES:
            for rang, (attache, genou, pied) in enumerate(PATTES):
                # Un insecte avance trois pattes pendant que les trois autres reculent
                sens = 1 if (rang + (cote > 0)) % 2 == 0 else -1
                pas = sens * AMPLITUDE_PAS * math.sin(phase)
                points = [
                    (attache[0], cote * attache[1]),
                    (genou[0] + pas / 2, cote * genou[1]),
                    (pied[0] + pas, cote * pied[1]),
                ]
                self._deplacer_forme(next(traits), points, x, y, angle)

    def _placer_antennes(self, x, y, angle):
        for trait, cote in zip(self.antennes, COTES):
            points = [(px, cote * py) for px, py in ANTENNE]
            self._deplacer_forme(trait, points, x, y, angle)

    def _placer_corps(self, x, y, angle):
        for forme, (centre, rayon_x, rayon_y) in zip(self.corps, PARTIES):
            # Dix points sur une ellipse, que tkinter lisse ensuite
            points = [
                (
                    centre + rayon_x * math.cos(i * math.pi / 5),
                    rayon_y * math.sin(i * math.pi / 5),
                )
                for i in range(10)
            ]
            self._deplacer_forme(forme, points, x, y, angle)

    def _placer_insigne(self, x, y, angle, visible):
        self.canvas.itemconfig(self.insigne, state="normal" if visible else "hidden")
        if visible:
            centre_abdomen = PARTIES[0][0] * self.echelle
            cx = x + centre_abdomen * math.cos(angle)
            cy = y + centre_abdomen * math.sin(angle)
            r = RAYON_INSIGNE * self.echelle
            self.canvas.coords(self.insigne, cx - r, cy - r, cx + r, cy + r)

    def _placer_miette(self, x, y, angle, visible):
        """Montre une miette devant la tête si la fourmi transporte de la nourriture."""
        self.canvas.itemconfig(self.miette, state="normal" if visible else "hidden")
        if visible:
            cx = x + POSITION_MIETTE * math.cos(angle)
            cy = y + POSITION_MIETTE * math.sin(angle)
            r = RAYON_MIETTE
            self.canvas.coords(self.miette, cx - r, cy - r, cx + r, cy + r)

    def _placer_bulles(self, x, y, vivante, intoxication, temps):
        """Fait monter deux bulles au-dessus d'une fourmi intoxiquée."""
        visible = vivante and intoxication >= SEUIL_BULLES
        for numero, bulle in enumerate(self.bulles):
            self.canvas.itemconfig(bulle, state="normal" if visible else "hidden")
            if visible:
                montee = (temps * 0.8 + numero * 7) % 14  # repart du bas après 14 px
                cx = x + (numero * 2 - 1) * 4
                cy = y - 7 - montee
                r = 1.5 + intoxication * 1.5
                self.canvas.coords(bulle, cx - r, cy - r, cx + r, cy + r)

    def _colorer(self, vivante, niveau):
        """Applique la teinte. Une fourmi morte de faim devient grise."""
        self.couleurs = (vivante, niveau)
        part = niveau / NIVEAUX_COULEUR
        # Le contour et les pattes sont des versions plus claires de la couleur
        corps = melanger(self.couleur, CORPS_INTOXIQUE, part)
        contour = melanger(
            melanger(self.couleur, BLANC, 0.45), CONTOUR_INTOXIQUE, part
        )
        patte = melanger(melanger(self.couleur, BLANC, 0.3), CONTOUR_INTOXIQUE, part)

        # La couleur d'une fourmi morte montre la cause : l'acide ou la faim
        if not vivante and niveau == NIVEAUX_COULEUR:
            corps = MORTE_EMPOISONNEE
        elif not vivante:
            corps = contour = patte = MORTE

        for forme in self.corps:
            self.canvas.itemconfig(forme, fill=corps, outline=contour)
        for trait in self.pattes + self.antennes:
            self.canvas.itemconfig(trait, fill=patte)
