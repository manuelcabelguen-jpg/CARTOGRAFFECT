#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""
Extraction verbatim des 176 entrées de `Cartograffect/Lexicon176.lean` et génération
d'une table clinique éditable munie de la coordonnée radiale d'activation autonome
`A_ring`, de l'indice symétrique `beta_EI` et du régime `ei_regime` dans
`data/config/lexicon176_radial_A.csv`.

Format CSV exporté (éditable directement dans Excel) :
  - Encodage   : UTF-8 avec BOM (`utf-8-sig`)
  - Séparateur : point-virgule (`;`) — évite toute collision avec le séparateur décimal
  - Décimales  : format canonique à point (`0.00`, `0.20`, `0.40`, `0.60`, `0.80`, `1.00` ;
                 `beta_EI` dans `{-1.00, -0.50, 0.00, 0.50, 1.00}`)
  - Fins ligne : LF (`\\n`)

Grille symétrique à 5 anneaux E/I pour Z = 3..7 :
  - A_ring ∈ {0.20, 0.40, 0.60, 0.80, 1.00}
  - beta_EI = (A_ring - 0.60) / 0.40 ∈ {-1.0, -0.5, 0.0, +0.5, +1.0}
  - 0.20 (beta_EI = -1.0) : inhibition_profonde (système inhibiteur / trophotrope profond)
  - 0.40 (beta_EI = -0.5) : inhibition_moderee (inhibition / apaisement modéré)
  - 0.60 (beta_EI =  0.0) : equilibre_EI (équilibre E/I, tonus basal modulé)
  - 0.80 (beta_EI = +0.5) : excitation_soutenue (système excitateur / ergotrope soutenu)
  - 1.00 (beta_EI = +1.0) : excitation_maximale (pic ergotrope / alarme ou exultation aiguë)

Règles structurelles fixes :
  - 8 opérateurs centraux (0, 0, Z) : A_ring = 0.00, beta_EI = 0.00, ei_regime = centre_suspension
  - 8 prototypes canoniques de Z = 2 : A_ring = 1.00, beta_EI = 1.00, ei_regime = prototype_z2 (verrouillé)
  - option1a_note = "legacy_v1_Y_coupling" sur les paires Q2 <-> Q4 où Lexicon176 v1.0.1
    place un état aversif à faible contrôle en Y > 0 ou un état apaisé en Y < 0
    (sans déplacer aucune coordonnée).
"""

from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path
import re
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
LEXICON_LEAN_PATH = REPO_ROOT / "Cartograffect" / "Lexicon176.lean"
OUTPUT_CSV_PATH = REPO_ROOT / "data" / "config" / "lexicon176_radial_A.csv"

CSV_DELIMITER = ";"
CSV_FIELDNAMES = [
    "id",
    "Z",
    "layer_scope",
    "label_fr",
    "type_geom",
    "X_crown",
    "Y_crown",
    "antagonist_id",
    "antagonist_label",
    "A_ring",
    "beta_EI",
    "ei_regime",
    "option1a_note",
]

ALLOWED_A_RINGS_Z3_Z7 = {0.20, 0.40, 0.60, 0.80, 1.00}
ALLOWED_EI_REGIMES = {
    "centre_suspension",
    "inhibition_profonde",
    "inhibition_moderee",
    "equilibre_EI",
    "excitation_soutenue",
    "excitation_maximale",
    "prototype_z2",
}
ALLOWED_OPTION1A_NOTES = {"", "legacy_v1_Y_coupling"}

ENTRY_RE = re.compile(r'⟨"([^"]+)",\s*⟨(-?\d+),\s*(-?\d+),\s*(\d+)⟩⟩')

# Grille clinique symétrique à 5 anneaux E/I {0.20, 0.40, 0.60, 0.80, 1.00}
# pour les 160 positions périphériques de Z = 3 à Z = 7.
CLINICAL_A_RING_Z3_Z7: dict[str, float] = {
    # Z = 3 (16 périphériques)
    "Enthousiasme": 0.80,
    "Ennui": 0.20,
    "Crainte": 0.80,
    "Curiosité": 0.60,
    "Consternation": 0.60,
    "Euphorie": 1.00,
    "Soulagement": 0.20,
    "Chagrin": 0.60,
    "Panique": 1.00,
    "Effroi": 1.00,
    "Émerveillement": 0.80,
    "Aplomb": 0.60,
    "Exaspération": 0.80,
    "Détente": 0.40,
    "Attrait": 0.60,
    "Retrait": 0.40,
    # Z = 4 (24 périphériques)
    "Exaltation": 1.00,
    "Langueur": 0.20,
    "Doute": 0.60,
    "Assurance": 0.60,
    "Envie": 0.80,
    "Haine": 1.00,
    "Amour": 0.80,
    "Ferveur": 0.80,
    "Sérénité": 0.20,
    "Plénitude": 0.20,
    "Honte": 0.80,
    "Vide": 0.20,
    "Anxiété": 0.80,
    "Manque": 0.60,
    "Mépris": 0.60,
    "Défiance": 0.60,
    "Fierté": 0.80,
    "Épanouissement": 0.60,
    "Affection": 0.60,
    "Admiration": 0.60,
    "Frustration": 0.80,
    "Acceptation": 0.40,
    "Estime": 0.60,
    "Rejet": 0.60,
    # Z = 5 (32 périphériques)
    "Puissance": 0.80,
    "Impuissance": 0.20,
    "Méfiance": 0.60,
    "Confiance": 0.60,
    "Invulnérabilité": 0.60,
    "Attachement": 0.60,
    "Engagement": 0.80,
    "Désenchantement": 0.40,
    "Intolérance": 0.80,
    "Injustice": 0.80,
    "Quiétude": 0.40,
    "Sécurité": 0.40,
    "Patience": 0.40,
    "Pessimisme": 0.40,
    "Fermeture": 0.60,
    "Désespoir": 0.20,
    "Insécurité": 0.80,
    "Inquiétude": 0.80,
    "Impatience": 0.80,
    "Vulnérabilité": 0.60,
    "Détachement": 0.20,
    "Désengagement": 0.20,
    "Optimisme": 0.60,
    "Ouverture": 0.60,
    "Espoir": 0.60,
    "Enchantement": 0.80,
    "Tolérance": 0.40,
    "Justice": 0.60,
    "Insatisfaction": 0.60,
    "Satisfaction": 0.60,
    "Intérêt": 0.60,
    "Désintérêt": 0.20,
    # Z = 6 (40 périphériques)
    "Élan": 1.00,
    "Inertie": 0.20,
    "Effacement": 0.40,
    "Affirmation": 0.80,
    "Ardeur": 0.80,
    "Angoisse": 1.00,
    "Allégresse": 0.80,
    "Fureur": 1.00,
    "Fougue": 1.00,
    "Frénésie": 1.00,
    "Jubilation": 1.00,
    "Terreur": 1.00,
    "Béatitude": 0.20,
    "Accablement": 0.20,
    "Apaisement": 0.40,
    "Morosité": 0.40,
    "Contemplation": 0.40,
    "Prostration": 0.20,
    "Félicité": 0.20,
    "Désolation": 0.80,
    "Rancœur": 0.60,
    "Amertume": 0.60,
    "Affolement": 1.00,
    "Écrasement": 0.60,
    "Fébrilité": 0.80,
    "Anéantissement": 0.20,
    "Désarroi": 0.80,
    "Lassitude": 0.20,
    "Entrain": 0.80,
    "Placidité": 0.40,
    "Liesse": 0.80,
    "Limpidité": 0.40,
    "Extase": 1.00,
    "Équanimité": 0.40,
    "Exultation": 1.00,
    "Harmonie": 0.40,
    "Tourment": 0.80,
    "Ataraxie": 0.20,
    "Triomphe": 1.00,
    "Abattement": 0.20,
    # Z = 7 (48 périphériques)
    "Infini": 0.80,
    "Néant": 0.20,
    "Déréliction": 0.60,
    "Communion": 0.60,
    "Transcendance": 0.80,
    "Déchirement": 1.00,
    "Exubérance": 1.00,
    "Horreur": 1.00,
    "Renaissance": 0.80,
    "Vertige": 1.00,
    "Élévation": 0.80,
    "Détresse": 1.00,
    "Enivrement": 1.00,
    "Révolte": 1.00,
    "Nirvana": 0.20,
    "Perdition": 0.60,
    "Paix": 0.20,
    "Oppression": 0.80,
    "Pérennité": 0.40,
    "Abîme": 0.60,
    "Abandon": 0.20,
    "Damnation": 0.80,
    "Silence": 0.20,
    "Résignation": 0.20,
    "Hantise": 0.80,
    "Isolement": 0.20,
    "Affliction": 0.80,
    "Mélancolie": 0.40,
    "Précarité": 0.60,
    "Déchéance": 0.20,
    "Sidération": 1.00,
    "Engloutissement": 0.80,
    "Tumulte": 1.00,
    "Pétrification": 0.80,
    "Éblouissement": 1.00,
    "Recueillement": 0.40,
    "Rayonnement": 0.80,
    "Contentement": 0.40,
    "Ravissement": 1.00,
    "Épiphanie": 0.80,
    "Louange": 0.80,
    "Lucidité": 0.60,
    "Effusion": 1.00,
    "Consentement": 0.40,
    "Rage": 1.00,
    "Impassibilité": 0.20,
    "Sublimation": 0.80,
    "Dissolution": 0.20,
}

# Paires Q2 (X < 0, Y > 0) <-> Q4 (X > 0, Y < 0) où Lexicon176 v1.0.1 place
# un état aversif faible-contrôle en Y > 0 ou un état apaisé/de sécurité stable en Y < 0.
LEGACY_V1_Y_COUPLING_PAIRS: tuple[tuple[str, str], ...] = (
    # Z = 3 (2 paires)
    ("Consternation", "Émerveillement"),
    ("Panique", "Soulagement"),
    # Z = 4 (2 paires)
    ("Anxiété", "Sérénité"),
    ("Manque", "Plénitude"),
    # Z = 5 (3 paires)
    ("Insécurité", "Sécurité"),
    ("Inquiétude", "Quiétude"),
    ("Désenchantement", "Enchantement"),
    # Z = 6 (7 paires)
    ("Tourment", "Ataraxie"),
    ("Angoisse", "Limpidité"),
    ("Frénésie", "Équanimité"),
    ("Terreur", "Harmonie"),
    ("Affolement", "Béatitude"),
    ("Fébrilité", "Contemplation"),
    ("Désarroi", "Félicité"),
    # Z = 7 (9 paires)
    ("Déchirement", "Recueillement"),
    ("Horreur", "Contentement"),
    ("Vertige", "Épiphanie"),
    ("Détresse", "Lucidité"),
    ("Hantise", "Nirvana"),
    ("Affliction", "Paix"),
    ("Précarité", "Pérennité"),
    ("Sidération", "Abandon"),
    ("Tumulte", "Silence"),
)

LEGACY_V1_Y_COUPLING_LABELS: frozenset[str] = frozenset(
    label for pair in LEGACY_V1_Y_COUPLING_PAIRS for label in pair
)


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def classify_geometry(x: int, y: int) -> str:
    """Classifie géométriquement un point selon `CoreAffectPoint.classifyGeometry`."""
    if x == 0 and y == 0:
        return "Centre"
    if x == 0 or y == 0:
        return "Axiale"
    if abs(x) == abs(y):
        return "Diagonale"
    return "Laterale"


def antagonist_point(x: int, y: int, z: int) -> tuple[int, int, int]:
    """Calcule l'antagoniste exact selon `Cartograffect.AffectiveMatrix.antagonistPoint`."""
    if x == 0 or y == 0 or abs(x) == abs(y):
        return (-x, -y, z)
    if (x > 0 and y < 0) or (x < 0 and y > 0):
        return (y, x, z)
    return (-y, -x, z)


def compute_layer_scope(z: int) -> str:
    """Retourne la portée de couche `Z0_Z5` ou `Z6_Z7`."""
    assert 0 <= z <= 7, f"Strate Z hors bornes [0, 7] : {z}"
    return "Z0_Z5" if z <= 5 else "Z6_Z7"


def compute_beta_ei(a_ring: float, type_geom: str) -> float:
    """Calcule l'indice symétrique E/I `beta_EI = (A_ring - 0.60) / 0.40` (0.00 sur les centres)."""
    if type_geom == "Centre":
        return 0.0
    val = round((a_ring - 0.60) / 0.40, 2)
    return 0.0 if abs(val) < 1e-12 else val


def classify_ei_regime(a_ring: float, z: int, type_geom: str) -> str:
    """Associe chaque entrée à son régime E/I discret."""
    if type_geom == "Centre":
        return "centre_suspension"
    if z == 2:
        return "prototype_z2"
    mapping = {
        0.20: "inhibition_profonde",
        0.40: "inhibition_moderee",
        0.60: "equilibre_EI",
        0.80: "excitation_soutenue",
        1.00: "excitation_maximale",
    }
    rounded = round(a_ring, 2)
    assert rounded in mapping, f"A_ring hors grille 5 anneaux pour Z={z} : {a_ring}"
    return mapping[rounded]


def dist_origin_to_segment(
    p1: tuple[float, float], p2: tuple[float, float]
) -> float:
    """Distance euclidienne minimale de l'origine (0, 0) au segment [p1, p2]."""
    x1, y1 = p1
    x2, y2 = p2
    dx = x2 - x1
    dy = y2 - y1
    norm_sq = dx * dx + dy * dy
    if norm_sq == 0.0:
        return math.hypot(x1, y1)
    t = -(x1 * dx + y1 * dy) / norm_sq
    t_clamped = max(0.0, min(1.0, t))
    proj_x = x1 + t_clamped * dx
    proj_y = y1 + t_clamped * dy
    return math.hypot(proj_x, proj_y)


def extract_all176_from_lean(lean_path: Path) -> list[tuple[str, int, int, int]]:
    """Extrait verbatim le bloc `all176Entries` depuis `Cartograffect/Lexicon176.lean`."""
    text = lean_path.read_text(encoding="utf-8")
    lines = text.splitlines()

    start_idx: int | None = None
    end_idx: int | None = None
    for idx, line in enumerate(lines):
        if start_idx is None:
            if line.startswith("def all176Entries : List LexiconEntry := ["):
                start_idx = idx
        else:
            if line.strip() == "]":
                end_idx = idx
                break

    assert start_idx is not None and end_idx is not None, (
        "Bloc `def all176Entries : List LexiconEntry := [ ... ]` introuvable dans Lexicon176.lean."
    )

    block = "\n".join(lines[start_idx : end_idx + 1])
    entries: list[tuple[str, int, int, int]] = []
    for match in ENTRY_RE.finditer(block):
        label, x_s, y_s, z_s = match.groups()
        entries.append((label, int(x_s), int(y_s), int(z_s)))

    assert len(entries) == 176, f"Attendu 176 entrées dans Lexicon176.lean, trouvé {len(entries)}."

    coords = [(x, y, z) for _, x, y, z in entries]
    labels = [label for label, _, _, _ in entries]
    assert len(set(coords)) == 176, "Collision de coordonnées dans all176Entries."
    assert len(set(labels)) == 176, "Doublon de label_fr dans all176Entries."

    for label, x, y, z in entries:
        is_valid = (x == 0 and y == 0) or (z >= 2 and abs(x) + abs(y) == 2 * z - 2)
        assert is_valid, f"Point géométriquement invalide : {label} ({x}, {y}, {z})"

    return entries


def build_rows(entries: list[tuple[str, int, int, int]]) -> list[dict[str, str]]:
    """Construit les 176 lignes structurées pour l'export CSV."""
    coord_to_record: dict[tuple[int, int, int], tuple[int, str]] = {}
    for idx, (label, x, y, z) in enumerate(entries, start=1):
        coord_to_record[(x, y, z)] = (idx, label)

    z3_z7_labels = {
        label for label, x, y, z in entries if z >= 3 and not (x == 0 and y == 0)
    }
    assert set(CLINICAL_A_RING_Z3_Z7.keys()) == z3_z7_labels, (
        "Désaccord entre CLINICAL_A_RING_Z3_Z7 et les 160 entrées périphériques Z=3..7 : "
        f"manquants={z3_z7_labels - set(CLINICAL_A_RING_Z3_Z7.keys())}, "
        f"en_trop={set(CLINICAL_A_RING_Z3_Z7.keys()) - z3_z7_labels}"
    )

    all_labels = {label for label, _, _, _ in entries}
    assert LEGACY_V1_Y_COUPLING_LABELS.issubset(all_labels), (
        f"Libellés LEGACY_V1_Y_COUPLING introuvables : {LEGACY_V1_Y_COUPLING_LABELS - all_labels}"
    )

    rows: list[dict[str, str]] = []
    for idx, (label, x, y, z) in enumerate(entries, start=1):
        type_geom = classify_geometry(x, y)
        antag_coord = antagonist_point(x, y, z)
        assert antag_coord in coord_to_record, (
            f"Antagoniste introuvable {antag_coord} pour {label} ({x}, {y}, {z})"
        )
        antag_id, antag_label = coord_to_record[antag_coord]

        if type_geom == "Centre":
            a_ring = 0.00
        elif z == 2:
            a_ring = 1.00
        else:
            a_ring = CLINICAL_A_RING_Z3_Z7[label]

        beta_ei = compute_beta_ei(a_ring, type_geom)
        ei_regime = classify_ei_regime(a_ring, z, type_geom)
        note = "legacy_v1_Y_coupling" if label in LEGACY_V1_Y_COUPLING_LABELS else ""

        rows.append(
            {
                "id": str(idx),
                "Z": str(z),
                "layer_scope": compute_layer_scope(z),
                "label_fr": label,
                "type_geom": type_geom,
                "X_crown": str(x),
                "Y_crown": str(y),
                "antagonist_id": str(antag_id),
                "antagonist_label": antag_label,
                "A_ring": f"{a_ring:.2f}",
                "beta_EI": f"{beta_ei:.2f}",
                "ei_regime": ei_regime,
                "option1a_note": note,
            }
        )

    return rows


def write_csv(rows: list[dict[str, str]], csv_path: Path) -> None:
    """Écrit la table CSV en UTF-8 avec BOM (`utf-8-sig`), séparateur `;` et fins de ligne LF."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=CSV_FIELDNAMES,
            delimiter=CSV_DELIMITER,
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)


def verify_csv(csv_path: Path) -> dict[str, object]:
    """Relit le CSV depuis le disque et exécute toutes les assertions géométriques et cliniques."""
    raw = csv_path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf"), "BOM UTF-8 manquant dans le fichier CSV."

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=CSV_DELIMITER)
        assert reader.fieldnames == CSV_FIELDNAMES, (
            f"En-tête CSV inattendu : {reader.fieldnames!r} != {CSV_FIELDNAMES!r}"
        )
        rows = list(reader)

    assert len(rows) == 176, f"Nombre total de lignes invalide : {len(rows)} != 176"

    by_id: dict[int, dict[str, object]] = {}
    z_counts: dict[int, int] = {}
    scope_counts: dict[str, int] = {"Z0_Z5": 0, "Z6_Z7": 0}
    geom_counts: dict[str, int] = {"Centre": 0, "Axiale": 0, "Diagonale": 0, "Laterale": 0}

    for row in rows:
        entry_id = int(row["id"])
        z = int(row["Z"])
        scope = row["layer_scope"]
        label = row["label_fr"]
        tgeom = row["type_geom"]
        x = int(row["X_crown"])
        y = int(row["Y_crown"])
        antag_id = int(row["antagonist_id"])
        antag_label = row["antagonist_label"]
        a_ring = round(float(row["A_ring"]), 2)
        beta_ei = round(float(row["beta_EI"]), 2)
        ei_regime = row["ei_regime"]
        note = row["option1a_note"]

        assert entry_id not in by_id, f"Identifiant dupliqué : {entry_id}"
        assert 0 <= z <= 7, f"Strate Z invalide : {z}"
        expected_scope = compute_layer_scope(z)
        assert scope == expected_scope, f"layer_scope incohérent pour id={entry_id}: {scope} != {expected_scope}"
        assert tgeom == classify_geometry(x, y), f"type_geom incohérent pour {label}: {tgeom}"
        assert (x == 0 and y == 0) or (z >= 2 and abs(x) + abs(y) == 2 * z - 2), (
            f"Invariant L1 violé pour {label}: ({x}, {y}, {z})"
        )
        assert ei_regime in ALLOWED_EI_REGIMES, f"ei_regime invalide pour {label}: {ei_regime!r}"
        assert note in ALLOWED_OPTION1A_NOTES, f"option1a_note invalide pour {label}: {note!r}"

        if tgeom == "Centre":
            assert x == 0 and y == 0, f"Centre non nul pour {label}"
            assert a_ring == 0.0, f"A_ring du centre {label} doit être 0.00, trouvé {a_ring}"
            assert beta_ei == 0.0, f"beta_EI du centre {label} doit être 0.00, trouvé {beta_ei}"
            assert ei_regime == "centre_suspension", f"ei_regime du centre {label} invalide: {ei_regime}"
            assert antag_id == entry_id and antag_label == label, (
                f"Centre {label} doit être point fixe de l'antagonisme"
            )
        elif z == 2:
            assert a_ring == 1.0, f"Prototype Z=2 {label} doit avoir A_ring = 1.00, trouvé {a_ring}"
            assert beta_ei == 1.0, f"Prototype Z=2 {label} doit avoir beta_EI = 1.00, trouvé {beta_ei}"
            assert ei_regime == "prototype_z2", f"ei_regime Z=2 {label} invalide: {ei_regime}"
        else:
            assert a_ring in ALLOWED_A_RINGS_Z3_Z7, (
                f"A_ring hors grille 5 anneaux {{0.20, 0.40, 0.60, 0.80, 1.00}} pour {label}: {a_ring}"
            )
            expected_beta = compute_beta_ei(a_ring, tgeom)
            assert beta_ei == expected_beta, (
                f"beta_EI incohérent pour {label}: {beta_ei} != {expected_beta}"
            )
            expected_regime = classify_ei_regime(a_ring, z, tgeom)
            assert ei_regime == expected_regime, (
                f"ei_regime incohérent pour {label}: {ei_regime} != {expected_regime}"
            )

        z_counts[z] = z_counts.get(z, 0) + 1
        scope_counts[scope] += 1
        geom_counts[tgeom] += 1

        by_id[entry_id] = {
            "id": entry_id,
            "Z": z,
            "layer_scope": scope,
            "label_fr": label,
            "type_geom": tgeom,
            "X": x,
            "Y": y,
            "antagonist_id": antag_id,
            "antagonist_label": antag_label,
            "A_ring": a_ring,
            "beta_EI": beta_ei,
            "ei_regime": ei_regime,
            "option1a_note": note,
        }

    expected_z_counts = {0: 1, 1: 1, 2: 9, 3: 17, 4: 25, 5: 33, 6: 41, 7: 49}
    assert z_counts == expected_z_counts, f"Effectifs par strate invalides : {z_counts}"
    assert scope_counts == {"Z0_Z5": 86, "Z6_Z7": 90}, f"Effectifs layer_scope invalides : {scope_counts}"
    assert geom_counts == {"Centre": 8, "Axiale": 24, "Diagonale": 24, "Laterale": 120}, (
        f"Effectifs géométriques invalides : {geom_counts}"
    )

    # Vérification stricte de l'involutivité des 84 paires périphériques et des cordes latérales
    seen_pairs: set[tuple[int, int]] = set()
    pair_counts_by_type: dict[str, int] = {"Axiale": 0, "Diagonale": 0, "Laterale": 0}
    min_lat_dist = math.inf
    min_lat_det = math.inf

    for eid, rec in by_id.items():
        if rec["type_geom"] == "Centre":
            continue
        aid = int(rec["antagonist_id"])  # type: ignore[arg-type]
        assert aid != eid, f"Position périphérique {rec['label_fr']} auto-antagoniste"
        antag = by_id[aid]
        assert antag["antagonist_id"] == eid, (
            f"Non-involutivité : {rec['label_fr']} -> {antag['label_fr']} -> id={antag['antagonist_id']}"
        )
        assert antag["label_fr"] == rec["antagonist_label"], (
            f"Label antagoniste incohérent pour id={eid}"
        )
        assert antag["Z"] == rec["Z"], f"Strate Z non conservée pour id={eid}"
        assert antag["type_geom"] == rec["type_geom"], f"type_geom non conservé pour id={eid}"

        expected_xyz = antagonist_point(int(rec["X"]), int(rec["Y"]), int(rec["Z"]))  # type: ignore[arg-type]
        actual_xyz = (int(antag["X"]), int(antag["Y"]), int(antag["Z"]))  # type: ignore[arg-type]
        assert actual_xyz == expected_xyz, (
            f"Coordonnée antagoniste invalide pour {rec['label_fr']}: {actual_xyz} != {expected_xyz}"
        )
        assert rec["option1a_note"] == antag["option1a_note"], (
            f"Marquage option1a_note asymétrique sur la paire {rec['label_fr']} <-> {antag['label_fr']}"
        )

        pair_key = (min(eid, aid), max(eid, aid))
        if pair_key not in seen_pairs:
            seen_pairs.add(pair_key)
            tgeom = str(rec["type_geom"])
            pair_counts_by_type[tgeom] += 1

            if rec["option1a_note"] == "legacy_v1_Y_coupling":
                x1, y1 = int(rec["X"]), int(rec["Y"])  # type: ignore[arg-type]
                x2, y2 = int(antag["X"]), int(antag["Y"])  # type: ignore[arg-type]
                is_q2_q4 = (x1 < 0 and y1 > 0 and x2 > 0 and y2 < 0) or (
                    x1 > 0 and y1 < 0 and x2 < 0 and y2 > 0
                )
                assert is_q2_q4, (
                    f"Marquage legacy_v1_Y_coupling hors Q2<->Q4 : {rec['label_fr']} <-> {antag['label_fr']}"
                )

            if tgeom == "Laterale":
                a1 = float(rec["A_ring"])  # type: ignore[arg-type]
                a2 = float(antag["A_ring"])  # type: ignore[arg-type]
                p1 = (a1 * float(rec["X"]), a1 * float(rec["Y"]))  # type: ignore[arg-type]
                p2 = (a2 * float(antag["X"]), a2 * float(antag["Y"]))  # type: ignore[arg-type]
                dist = dist_origin_to_segment(p1, p2)
                det_abs = abs(p1[0] * p2[1] - p1[1] * p2[0])
                assert dist > 0.0, (
                    f"Corde latérale passant par (0,0) : {rec['label_fr']} <-> {antag['label_fr']}"
                )
                assert det_abs > 0.0, (
                    f"|det(P1, P2)| nul sur paire latérale : {rec['label_fr']} <-> {antag['label_fr']}"
                )
                min_lat_dist = min(min_lat_dist, dist)
                min_lat_det = min(min_lat_det, det_abs)

    assert len(seen_pairs) == 84, f"Nombre de paires involutives invalide : {len(seen_pairs)} != 84"
    assert pair_counts_by_type == {"Axiale": 12, "Diagonale": 12, "Laterale": 60}, (
        f"Répartition des 84 paires invalide : {pair_counts_by_type}"
    )

    return {
        "total_rows": len(rows),
        "scope_counts": scope_counts,
        "geom_counts": geom_counts,
        "pairs_total": len(seen_pairs),
        "pair_counts_by_type": pair_counts_by_type,
        "min_lat_dist": min_lat_dist,
        "min_lat_det": min_lat_det,
        "legacy_marked_rows": sum(1 for r in by_id.values() if r["option1a_note"] == "legacy_v1_Y_coupling"),
    }


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(
        description="Extrait Lexicon176 verbatim et génère/vérifie data/config/lexicon176_radial_A.csv."
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Relit et vérifie data/config/lexicon176_radial_A.csv sans le réécrire.",
    )
    args = parser.parse_args(argv)

    if not args.verify_only:
        entries = extract_all176_from_lean(LEXICON_LEAN_PATH)
        rows = build_rows(entries)
        write_csv(rows, OUTPUT_CSV_PATH)
        print(
            f"[OK] Export écrit dans {OUTPUT_CSV_PATH.relative_to(REPO_ROOT).as_posix()} "
            f"(UTF-8 BOM, séparateur '{CSV_DELIMITER}', {len(rows)} lignes)."
        )

    summary = verify_csv(OUTPUT_CSV_PATH)
    print(
        f"[PASS] Assertions vérifiées : total={summary['total_rows']} "
        f"(Z0_Z5={summary['scope_counts']['Z0_Z5']}, Z6_Z7={summary['scope_counts']['Z6_Z7']}), "
        f"centres={summary['geom_counts']['Centre']}, "
        f"paires_involutives={summary['pairs_total']} "
        f"(axiales={summary['pair_counts_by_type']['Axiale']}, "
        f"diagonales={summary['pair_counts_by_type']['Diagonale']}, "
        f"latérales={summary['pair_counts_by_type']['Laterale']}), "
        f"legacy_v1_Y_coupling={summary['legacy_marked_rows']} entrées, "
        f"60/60 cordes latérales valides (min dist={summary['min_lat_dist']:.6f} > 0, "
        f"min |det|={summary['min_lat_det']:.6f} > 0)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
