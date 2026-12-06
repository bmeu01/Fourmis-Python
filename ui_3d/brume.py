"""La brume de la vue 3D : phéromones, nuages d'acide, halo et bulles des fourmis intoxiquées.

Chaque petit nuage est un carré toujours tourné vers la caméra. C'est la carte
graphique (le petit programme GLSL ci-dessous) qui le tourne, le fait respirer,
onduler et monter : Python ne refait le maillage que quand les quantités changent.

Chaque nuage a un centre, une taille, une couleur (avec son opacité) et une
« phase » : un nombre qui décale son mouvement. Pour une traînée de phéromone,
la phase grandit le long du chemin, ce qui fait courir une vague de lumière.
"""

import numpy as np
from panda3d.core import (ColorBlendAttrib, Geom, GeomNode, GeomTriangles, GeomVertexArrayFormat, GeomVertexData,
                          GeomVertexFormat, InternalName, NodePath, OmniBoundingVolume, Shader, TransparencyAttrib)

SOMMETS = """
#version 330
uniform mat4 p3d_ModelViewMatrix;
uniform mat4 p3d_ProjectionMatrix;
uniform float osg_FrameTime;
uniform float montee;   // > 0 : des bulles qui montent de cette hauteur puis recommencent
uniform float vague;    // vitesse de la vague qui court le long d'une traînée (0 : pas de vague)
in vec4 p3d_Vertex;
in vec4 p3d_Color;
in vec4 p3d_MultiTexCoord0;  // coin x, coin y, taille, phase
out vec4 couleur;
out vec2 coin;
out float graine;

void main() {
    float t = osg_FrameTime;
    float taille = p3d_MultiTexCoord0.z;
    float phase = p3d_MultiTexCoord0.w;
    vec4 centre = p3d_Vertex;
    float alpha = p3d_Color.a;
    if (montee > 0.0) {
        float k = fract(t * 0.7 + phase);
        centre.z += k * montee;
        centre.x += sin(t * 6.0 + phase * 20.0) * montee * 0.06;
        alpha *= smoothstep(0.0, 0.15, k) * (1.0 - smoothstep(0.65, 1.0, k));
    } else {
        // La brume respire, monte et descend un peu
        taille *= 1.0 + 0.16 * sin(t * 1.4 + phase * 7.0);
        centre.z += taille * 0.3 * sin(t * 0.9 + phase * 5.0);
        if (vague > 0.0) {
            alpha *= 0.45 + 0.55 * (0.5 + 0.5 * sin(phase - t * vague));
        }
    }
    // Chaque nuage tourne lentement sur lui-même, pour ne pas tous se ressembler
    float a = phase * 3.7 + t * 0.25 * (fract(phase * 13.0) - 0.5);
    vec2 c = p3d_MultiTexCoord0.xy;
    vec2 tourne = vec2(c.x * cos(a) - c.y * sin(a), c.x * sin(a) + c.y * cos(a));
    vec4 vue = p3d_ModelViewMatrix * centre;
    float echelle = length(p3d_ModelViewMatrix[0].xyz);
    vue.xy += tourne * taille * echelle;
    gl_Position = p3d_ProjectionMatrix * vue;
    couleur = vec4(p3d_Color.rgb, alpha);
    coin = c;
    graine = phase;
}
"""

PIXELS = """
#version 330
uniform float anneau;  // 1 : une bulle (un anneau clair), 0 : de la brume
in vec4 couleur;
in vec2 coin;
in float graine;
out vec4 p3d_FragColor;

float hasard(vec2 p) {
    return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453);
}

float bruit(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hasard(i), hasard(i + vec2(1, 0)), f.x),
               mix(hasard(i + vec2(0, 1)), hasard(i + vec2(1, 1)), f.x), f.y);
}

void main() {
    float r = length(coin);
    float a;
    float ombre = 1.0;
    if (anneau > 0.5) {
        a = smoothstep(1.0, 0.82, r) * smoothstep(0.45, 0.75, r);
        a += 0.8 * smoothstep(0.32, 0.0, length(coin - vec2(-0.35, 0.35)));  // le reflet
    } else {
        a = pow(max(0.0, 1.0 - r * r), 1.6);
        vec2 p = coin * 2.2 + vec2(graine * 5.3, graine * 2.9);
        float n = 0.6 * bruit(p) + 0.4 * bruit(p * 2.3);
        a *= 0.45 + 0.55 * n;  // des volutes
        ombre = 0.7 + 0.5 * n - 0.15 * coin.y;  // plus clair en haut et sur les volutes : du relief
    }
    a *= couleur.a;
    if (a < 0.004) {
        discard;
    }
    p3d_FragColor = vec4(couleur.rgb * ombre, a);
}
"""

_format = None
_shader = None
COINS = np.array([(-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0)])


def format_nuages():
    global _format
    if _format is None:
        tableau = GeomVertexArrayFormat()
        tableau.addColumn(InternalName.getVertex(), 3, Geom.NTFloat32, Geom.CPoint)
        tableau.addColumn(InternalName.getColor(), 4, Geom.NTFloat32, Geom.CColor)
        tableau.addColumn(InternalName.getTexcoord(), 4, Geom.NTFloat32, Geom.CTexcoord)
        _format = GeomVertexFormat.registerFormat(GeomVertexFormat(tableau))
    return _format


def shader():
    global _shader
    if _shader is None:
        _shader = Shader.make(Shader.SL_GLSL, SOMMETS, PIXELS)
    return _shader


def couche(parent, nom, ordre, montee=0.0, vague=0.0, anneau=False, lumineuse=False):
    """Un calque de brume : transparent, sans ombre, dessiné après le décor."""
    calque = parent.attachNewNode(nom)
    calque.setShader(shader(), 50)
    calque.setShaderInput("montee", float(montee))
    calque.setShaderInput("vague", float(vague))
    calque.setShaderInput("anneau", 1.0 if anneau else 0.0)
    calque.setTransparency(TransparencyAttrib.MAlpha)
    if lumineuse:  # les couleurs s'ajoutent : la brume brille au lieu de voiler
        calque.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha,
                                               ColorBlendAttrib.OOne))
    calque.setDepthWrite(False)
    calque.setTwoSided(True)
    calque.setBin("transparent", ordre)
    return calque


def nuages(centres, tailles, couleurs, phases, nom="brume"):
    """Un objet Panda3D avec un carré par nuage. couleurs : (n, 4) ou une seule couleur."""
    centres = np.asarray(centres, dtype=np.float32).reshape(-1, 3)
    n = len(centres)
    if n == 0:
        return NodePath(nom)
    couleurs = np.broadcast_to(np.asarray(couleurs, dtype=np.float32), (n, 4))
    donnees = np.empty((n, 4, 11), dtype=np.float32)
    donnees[:, :, 0:3] = centres[:, None, :]
    donnees[:, :, 3:7] = couleurs[:, None, :]
    donnees[:, :, 7:9] = COINS[None, :, :]
    donnees[:, :, 9] = np.broadcast_to(np.asarray(tailles, dtype=np.float32), (n,))[:, None]
    donnees[:, :, 10] = np.broadcast_to(np.asarray(phases, dtype=np.float32), (n,))[:, None]
    vdata = GeomVertexData(nom, format_nuages(), Geom.UHStream)
    vdata.uncleanSetNumRows(4 * n)
    memoryview(vdata.modifyArray(0)).cast("B")[:] = donnees.tobytes()
    base = (np.arange(n, dtype=np.uint32) * 4)[:, None]
    triangles = np.hstack([base, base + 1, base + 2, base, base + 2, base + 3])
    prim = GeomTriangles(Geom.UHStream)
    prim.setIndexType(Geom.NTUint32)
    indices = prim.modifyVertices()
    indices.uncleanSetNumRows(6 * n)
    memoryview(indices).cast("B")[:] = triangles.tobytes()
    geom = Geom(vdata)
    geom.addPrimitive(prim)
    noeud = GeomNode(nom)
    noeud.addGeom(geom)
    noeud.setBounds(OmniBoundingVolume())  # la carte graphique déplace les nuages : on ne les coupe jamais
    noeud.setFinal(True)
    return NodePath(noeud)


def remplacer(calque, objet):
    calque.getChildren().detach()
    if objet is not None and not objet.isEmpty():
        objet.reparentTo(calque)


def le_long(chemin, pas):
    """Des points tous les "pas" mètres le long d'un chemin (n, 2), avec leur fraction 0..1 du trajet."""
    chemin = np.asarray(chemin, dtype=float)
    longueurs = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(chemin, axis=0), axis=1))])
    total = longueurs[-1]
    if total <= 0:
        return np.zeros((0, 2)), np.zeros(0), np.zeros((0, 2)), 0.0
    distances = np.arange(pas / 2, total, pas)
    points = np.column_stack([np.interp(distances, longueurs, chemin[:, k]) for k in range(2)])
    tangentes = np.gradient(points, axis=0) if len(points) > 1 else np.array([[1.0, 0.0]])
    tangentes /= np.maximum(np.linalg.norm(tangentes, axis=1, keepdims=True), 1e-9)
    normales = np.column_stack([-tangentes[:, 1], tangentes[:, 0]])
    return points, distances / total, normales, total
