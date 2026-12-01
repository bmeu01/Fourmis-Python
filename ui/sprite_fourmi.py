"""Dessin d'une fourmi vue de dessus, orientée dans le sens de sa marche."""

import math

CORPS = "#D2691E"
CONTOUR = "#FFB066"
PATTE = "#E8A060"
MORTE = "#696969"

# Toutes les coordonnées sont données pour une fourmi tournée vers la droite,
# (0, 0) étant son milieu.

# Les trois parties du corps : (centre x, rayon x, rayon y)
PARTIES = [
    (-6.5, 5.0, 3.6),  # abdomen
    (0.0, 2.8, 1.8),  # thorax
    (4.8, 2.8, 2.6),  # tête
]

# Les pattes d'un côté : attache, genou, pied
PATTES = [
    ((1.5, 1), (4.0, 5.0), (7.5, 7.0)),  # avant
    ((0.0, 1), (0.0, 5.5), (-1.0, 8.5)),  # milieu
    ((-1.5, 1), (-4.5, 5.0), (-9.0, 7.5)),  # arrière
]

ANTENNE = ((6.5, 1.0), (9.5, 3.5), (12.5, 3.0))

AMPLITUDE_PAS = 2.2  # de combien un pied avance ou recule en marchant


class SpriteFourmi:
    """Les formes d'une fourmi sont créées une fois, puis seulement déplacées."""

    def __init__(self, canvas):
        self.canvas = canvas
        self.vivante = None  # couleur actuellement affichée
        # Créés en premier : le corps passe par-dessus les pattes
        self.pattes = [self._creer_trait() for _ in range(2 * len(PATTES))]
        self.antennes = [self._creer_trait() for _ in range(2)]
        self.corps = [
            canvas.create_polygon(0, 0, 0, 0, 0, 0, smooth=True, tags="fourmi")
            for _ in PARTIES
        ]

    def _creer_trait(self):
        return self.canvas.create_line(0, 0, 0, 0, width=1, tags="fourmi")

    def placer(self, x, y, angle, phase, vivante):
        """Dessine la fourmi en (x, y). "phase" fait bouger les pattes."""
        cos, sin = math.cos(angle), math.sin(angle)

        def tourner(points):
            coords = []
            for px, py in points:
                coords.append(x + px * cos - py * sin)
                coords.append(y + px * sin + py * cos)
            return coords

        numero_patte = 0
        for cote in (-1, 1):
            for rang, (attache, genou, pied) in enumerate(PATTES):
                # Marche d'insecte : trois pattes avancent quand les trois autres reculent
                sens = 1 if (rang + (cote > 0)) % 2 == 0 else -1
                pas = sens * AMPLITUDE_PAS * math.sin(phase)
                points = [
                    (attache[0], cote * attache[1]),
                    (genou[0] + pas / 2, cote * genou[1]),
                    (pied[0] + pas, cote * pied[1]),
                ]
                self.canvas.coords(self.pattes[numero_patte], *tourner(points))
                numero_patte += 1

        for antenne, cote in zip(self.antennes, (-1, 1)):
            points = [(px, cote * py) for px, py in ANTENNE]
            self.canvas.coords(antenne, *tourner(points))

        for forme, (centre, rayon_x, rayon_y) in zip(self.corps, PARTIES):
            points = [
                (
                    centre + rayon_x * math.cos(i * math.pi / 5),
                    rayon_y * math.sin(i * math.pi / 5),
                )
                for i in range(10)
            ]
            self.canvas.coords(forme, *tourner(points))

        if vivante != self.vivante:
            self._colorer(vivante)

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
