"""Le dessin d'une fourmi vue de dessus, tournée dans le sens de sa marche."""

import math

CORPS = "#D2691E"
CONTOUR = "#FFB066"
PATTE = "#E8A060"
MORTE = "#696969"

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


class SpriteFourmi:
    """Crée les formes d'une fourmi une seule fois puis les déplace."""

    def __init__(self, canvas):
        self.canvas = canvas
        self.vivante = None  # None : les couleurs ne sont pas encore choisies

        # L'ordre de création compte : le corps passe par-dessus les pattes
        self.pattes = [self._creer_trait() for _ in range(2 * len(PATTES))]
        self.antennes = [self._creer_trait() for _ in COTES]
        self.corps = [
            canvas.create_polygon(0, 0, 0, 0, 0, 0, smooth=True, tags="fourmi")
            for _ in PARTIES
        ]

    def _creer_trait(self):
        return self.canvas.create_line(0, 0, 0, 0, width=1, tags="fourmi")

    def placer(self, x, y, angle, phase, vivante):
        """Dessine la fourmi au point (x, y).

        "angle" donne sa direction en radians. "phase" fait bouger les pattes.
        """
        self._placer_pattes(x, y, angle, phase)
        self._placer_antennes(x, y, angle)
        self._placer_corps(x, y, angle)

        # Changer les couleurs coûte du temps : le faire seulement si nécessaire
        if vivante != self.vivante:
            self._colorer(vivante)

    def _deplacer_forme(self, forme, points, x, y, angle):
        """Tourne les points de "angle", les pose en (x, y) puis déplace la forme."""
        cos, sin = math.cos(angle), math.sin(angle)
        coords = []
        for px, py in points:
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

    def _colorer(self, vivante):
        self.vivante = vivante
        for forme in self.corps:
            self.canvas.itemconfig(
                forme,
                fill=CORPS if vivante else MORTE,
                outline=CONTOUR if vivante else MORTE,
            )
        for trait in self.pattes + self.antennes:
            self.canvas.itemconfig(trait, fill=PATTE if vivante else MORTE)
