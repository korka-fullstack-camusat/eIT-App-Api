"""Génération des documents PDF — Décharge et Attestation de mise à disposition (ReportLab)."""
import datetime
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, ListFlowable, ListItem,
)

# ── Couleurs Camusat ───────────────────────────────────────────────────────────
BLUE  = colors.HexColor("#003c71")
RED   = colors.HexColor("#c0392b")
GREY  = colors.HexColor("#64748b")
LGREY = colors.HexColor("#f1f5f9")

# ── Mapping type matériel → libellé français ──────────────────────────────────
TYPE_LABELS = {
    "ORDINATEUR_PORTABLE": ("Un ordinateur portable",   "m"),
    "ORDINATEUR_FIXE":     ("Un ordinateur de bureau",  "m"),
    "ECRAN":               ("Un écran",                 "m"),
    "SOURIS":              ("Une souris",               "f"),
    "CLAVIER":             ("Un clavier",               "m"),
    "TELEPHONE":           ("Un téléphone portable",    "m"),
    "TABLETTE":            ("Une tablette",             "f"),
    "IMPRIMANTE":          ("Une imprimante",           "f"),
    "SWITCH":              ("Un switch réseau",         "m"),
    "ROUTEUR":             ("Un routeur",               "m"),
    "ONDULEUR":            ("Un onduleur",              "m"),
    "AP":                  ("Un point d'accès",         "m"),
    "SERVEUR":             ("Un serveur",               "m"),
    "PARE_FEU":            ("Un pare-feu",              "m"),
    "CASQUE":              ("Un casque",                "m"),
    "AUTRE":               ("Un matériel informatique", "m"),
}


def _mat_description(m) -> str:
    """Retourne la ligne bullet d'un matériel : type marque modele, identifiant."""
    label, _ = TYPE_LABELS.get(m.type_materiel, ("Un matériel", "m"))
    base = f"{label} {m.marque}"
    if m.modele:
        base += f" {m.modele}"

    # Identifiant le plus pertinent
    ident = None
    if m.adresse_mac:
        ident = f"Adresse MAC : {m.adresse_mac}"
    if m.numero_serie:
        sn_label = "S/N"
        ident = f"{sn_label} : {m.numero_serie}" if not ident else f"{ident} — {sn_label} : {m.numero_serie}"

    return f"{base}, {ident}" if ident else base


# ── Styles communs ─────────────────────────────────────────────────────────────
def _build_styles():
    base = getSampleStyleSheet()

    header_co = ParagraphStyle(
        "header_co", fontName="Helvetica-Bold", fontSize=9,
        textColor=BLUE, leading=13,
    )
    header_addr = ParagraphStyle(
        "header_addr", fontName="Helvetica", fontSize=8,
        textColor=GREY, leading=12, alignment=2,
    )
    date_style = ParagraphStyle(
        "date_s", fontName="Helvetica", fontSize=10,
        alignment=2, spaceAfter=6,
    )
    objet_style = ParagraphStyle(
        "objet_s", fontName="Helvetica-Bold", fontSize=11,
        spaceBefore=4, spaceAfter=10,
        borderPad=6,
    )
    body_style = ParagraphStyle(
        "body_s", fontName="Helvetica", fontSize=10,
        leading=15, spaceAfter=8, alignment=4,  # 4 = justify
    )
    bold_inline = ParagraphStyle(
        "bold_inline", fontName="Helvetica-Bold", fontSize=10,
        leading=15, spaceAfter=8, alignment=4,
    )
    bullet_style = ParagraphStyle(
        "bullet_s", fontName="Helvetica", fontSize=10,
        leading=15, leftIndent=0,
    )
    sig_label = ParagraphStyle(
        "sig_label", fontName="Helvetica-Bold", fontSize=10,
        alignment=1, spaceAfter=2,
    )
    sig_name = ParagraphStyle(
        "sig_name", fontName="Helvetica-Bold", fontSize=10,
        alignment=1, textColor=BLUE,
    )
    footer_style = ParagraphStyle(
        "footer_s", fontName="Helvetica", fontSize=8,
        textColor=GREY, alignment=1,
    )
    return dict(
        header_co=header_co, header_addr=header_addr,
        date_style=date_style, objet_style=objet_style,
        body_style=body_style, bold_inline=bold_inline,
        bullet_style=bullet_style,
        sig_label=sig_label, sig_name=sig_name,
        footer_style=footer_style,
    )


# ═══════════════════════════════════════════════════════════════════════════════
# ATTESTATION DE MISE À DISPOSITION (1 ou N matériels d'un même employé)
# ═══════════════════════════════════════════════════════════════════════════════
def generate_attestation_pdf(attributions: list) -> bytes:
    """
    Génère l'attestation de mise à disposition pour TOUTES les attributions
    actives d'un employé (liste d'objets Attribution avec .materiel chargé).
    """
    if not attributions:
        raise ValueError("Aucune attribution fournie")

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=2.5 * cm, rightMargin=2.5 * cm,
        topMargin=2 * cm, bottomMargin=2.5 * cm,
    )

    st  = _build_styles()
    ref = attributions[0]          # référence pour les infos employé
    today = datetime.date.today()

    story = []

    # ── En-tête : 2 colonnes ──────────────────────────────────────────────────
    header_data = [[
        Paragraph(
            "<b>CAMUSAT SENEGAL</b><br/>"
            "00 (221) 33 865 10 01<br/>"
            "contact@camusat.com<br/>"
            "www.camusat.com",
            st["header_co"],
        ),
        Paragraph(
            "10083 Sacré Cœur 3, VDN - Immeuble<br/>"
            "Sourok 9 - 1er Etage, Dakar BP 45923,<br/>"
            "Sénégal",
            st["header_addr"],
        ),
    ]]
    ht = Table(header_data, colWidths=[9 * cm, 8 * cm])
    ht.setStyle(TableStyle([
        ("VALIGN",  (0, 0), (-1, -1), "TOP"),
        ("PADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(ht)
    story.append(Spacer(1, 0.3 * cm))

    # Filet rouge + bleu (imite le bas de page camusat en haut)
    story.append(HRFlowable(width="100%", thickness=2, color=RED,   spaceAfter=1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLUE,  spaceAfter=8))
    story.append(Spacer(1, 0.4 * cm))

    # ── Date ──────────────────────────────────────────────────────────────────
    story.append(Paragraph(
        f"Date, le {today.strftime('%d/%m/%Y')}",
        st["date_style"],
    ))
    story.append(Spacer(1, 0.3 * cm))

    # ── Objet ─────────────────────────────────────────────────────────────────
    story.append(Paragraph(
        "<u><b>Objet</b></u> : Attestation de mise à disposition de matériels informatiques",
        st["objet_style"],
    ))
    story.append(Spacer(1, 0.3 * cm))

    # ── Corps — intro ─────────────────────────────────────────────────────────
    nom_complet = f"{ref.employee_prenom or ''} {ref.employee_nom}".strip()
    story.append(Paragraph(
        f"Je soussigné(e) <b>{nom_complet}</b> certifie avoir reçu les matériels suivants :",
        st["body_style"],
    ))
    story.append(Spacer(1, 0.2 * cm))

    # ── Liste à puces des matériels ───────────────────────────────────────────
    items = [
        ListItem(
            Paragraph(_mat_description(a.materiel), st["bullet_style"]),
            bulletColor=BLUE, bulletType="bullet", leftIndent=20, bulletFontSize=12,
        )
        for a in attributions if a.materiel
    ]
    story.append(ListFlowable(items, bulletType="bullet", leftIndent=10))
    story.append(Spacer(1, 0.5 * cm))

    # ── Paragraphes légaux ────────────────────────────────────────────────────
    story.append(Paragraph(
        "Nous vous rappelons que les matériels susvisés mis à votre disposition ce jour "
        "ne peuvent en aucun cas être utilisés pour des raisons personnelles. "
        "Leur usage doit en effet rester strictement professionnel.",
        st["body_style"],
    ))

    story.append(Paragraph(
        "Par la présente attestation contre signée de remise du matériel informatique, "
        "vous vous engagez à restituer ces matériels à <b>CAMUSAT SENEGAL</b> "
        "à la fin de votre contrat de travail.",
        st["body_style"],
    ))

    story.append(Paragraph(
        "Nous vous prions d'agréer, Monsieur/Madame, nos salutations distinguées.",
        st["body_style"],
    ))
    story.append(Spacer(1, 1.2 * cm))

    # ── Bloc signatures ───────────────────────────────────────────────────────
    sig_data = [[
        Paragraph("L'intéressé(e) :", st["sig_label"]),
        Paragraph("L'Assistant Informatique", st["sig_label"]),
    ]]
    sig_table = Table(sig_data, colWidths=[8.5 * cm, 8.5 * cm])
    sig_table.setStyle(TableStyle([
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 50),  # espace pour signature
    ]))
    story.append(sig_table)

    # Nom responsable IT sous la colonne droite
    name_data = [["", Paragraph("Libasse SARR", st["sig_name"])]]
    name_table = Table(name_data, colWidths=[8.5 * cm, 8.5 * cm])
    name_table.setStyle(TableStyle([("PADDING", (0, 0), (-1, -1), 0)]))
    story.append(name_table)

    story.append(Spacer(1, 1 * cm))

    # ── Filets bas de page + logo texte ───────────────────────────────────────
    story.append(HRFlowable(width="100%", thickness=2, color=RED,  spaceAfter=1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLUE, spaceAfter=6))

    doc.build(story)
    return buf.getvalue()


# ═══════════════════════════════════════════════════════════════════════════════
# DÉCHARGE (inchangée, par attribution)
# ═══════════════════════════════════════════════════════════════════════════════
def _val(v) -> str:
    """Valeur lisible d'un champ (enum → sa valeur)."""
    if v is None:
        return ""
    return str(getattr(v, "value", v))


TYPE_COURT = {
    "ORDINATEUR_PORTABLE": "PC Portable", "ORDINATEUR_FIXE": "PC Fixe", "ECRAN": "Écran",
    "SOURIS": "Souris", "CLAVIER": "Clavier", "TELEPHONE": "Téléphone", "TABLETTE": "Tablette",
    "IMPRIMANTE": "Imprimante", "SWITCH": "Switch", "ROUTEUR": "Routeur", "ONDULEUR": "Onduleur",
    "AP": "Point d'accès", "SERVEUR": "Serveur", "PARE_FEU": "Pare-feu", "CASQUE": "Casque", "AUTRE": "Autre",
}
ETAT_LBL = {"NEUF": "Neuf", "BON": "Bon", "USAGE": "Usagé", "DEFECTUEUX": "Défectueux"}


def _entete(story, st):
    header_data = [[
        Paragraph(
            "<b>CAMUSAT SENEGAL</b><br/>00 (221) 33 865 10 01<br/>contact@camusat.com<br/>www.camusat.com",
            st["header_co"],
        ),
        Paragraph(
            "10083 Sacré Cœur 3, VDN - Immeuble<br/>Sourok 9 - 1er Etage, Dakar BP 45923,<br/>Sénégal",
            st["header_addr"],
        ),
    ]]
    ht = Table(header_data, colWidths=[9 * cm, 8 * cm])
    ht.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("PADDING", (0, 0), (-1, -1), 0)]))
    story.append(ht)
    story.append(Spacer(1, 0.3 * cm))
    story.append(HRFlowable(width="100%", thickness=2, color=RED, spaceAfter=1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLUE, spaceAfter=8))


def _pied(story):
    story.append(Spacer(1, 0.8 * cm))
    story.append(HRFlowable(width="100%", thickness=2, color=RED, spaceAfter=1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLUE, spaceAfter=6))


def _table_infos(rows, st):
    cell = ParagraphStyle("cell_i", fontName="Helvetica", fontSize=9, leading=12)
    data = [[Paragraph(f"<b>{k}</b>", cell), Paragraph(v or "—", cell)] for k, v in rows]
    t = Table(data, colWidths=[4.5 * cm, 12.5 * cm])
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("BACKGROUND", (0, 0), (0, -1), LGREY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def _table_materiels(header, rows, widths):
    cell = ParagraphStyle("cell_m", fontName="Helvetica", fontSize=8.5, leading=11)
    head = ParagraphStyle("head_m", fontName="Helvetica-Bold", fontSize=8.5, leading=11, textColor=colors.white)
    data = [[Paragraph(h, head) for h in header]] + [[Paragraph(c or "—", cell) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLUE),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LGREY]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def _signatures(story, st, gauche: str, droite: str, nom_droite: str | None = "Libasse SARR"):
    sig = Table([[Paragraph(gauche, st["sig_label"]), Paragraph(droite, st["sig_label"])]], colWidths=[8.5 * cm, 8.5 * cm])
    sig.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 50)]))
    story.append(sig)
    if nom_droite:
        nt = Table([["", Paragraph(nom_droite, st["sig_name"])]], colWidths=[8.5 * cm, 8.5 * cm])
        nt.setStyle(TableStyle([("PADDING", (0, 0), (-1, -1), 0)]))
        story.append(nt)


# ═══════════════════════════════════════════════════════════════════════════════
# FICHE DE DÉCHARGE (1 ou N matériels remis à un même employé)
# ═══════════════════════════════════════════════════════════════════════════════
def generate_decharge_pdf(attributions) -> bytes:
    """Fiche de décharge de remise de matériel. Accepte une attribution ou une liste."""
    attrs = attributions if isinstance(attributions, (list, tuple)) else [attributions]
    attrs = [a for a in attrs if a is not None]
    if not attrs:
        raise ValueError("Aucune attribution fournie")
    a0 = attrs[0]
    st = _build_styles()
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=1.8 * cm, bottomMargin=2 * cm,
                            title="Fiche de décharge", author="Camusat Sénégal")
    story = []
    _entete(story, st)
    story.append(Paragraph(f"Dakar, le {datetime.date.today().strftime('%d/%m/%Y')}", st["date_style"]))
    story.append(Paragraph("<u><b>Objet</b></u> : Fiche de décharge — remise de matériel informatique", st["objet_style"]))

    dates = sorted({a.date_attribution for a in attrs if a.date_attribution})
    story.append(_table_infos([
        ("Nom & Prénom", f"{a0.employee_prenom or ''} {a0.employee_nom or ''}".strip()),
        ("Matricule", a0.employee_matricule),
        ("Service", a0.employee_service),
        ("Fonction", a0.employee_poste),
        ("Date de remise", ", ".join(d.strftime("%d/%m/%Y") for d in dates)),
    ], st))
    story.append(Spacer(1, 0.5 * cm))

    story.append(Paragraph(f"<b>Matériel remis ({len(attrs)})</b>", st["body_style"]))
    rows = []
    for i, a in enumerate(attrs, 1):
        m = a.materiel
        if not m:
            continue
        ident = " / ".join(x for x in [m.numero_serie, m.adresse_mac] if x)
        rows.append([
            str(i), TYPE_COURT.get(_val(m.type_materiel), _val(m.type_materiel)),
            f"{m.marque} {m.modele or ''}".strip(), ident, m.reference or "",
            ETAT_LBL.get(_val(a.etat_remise) or _val(m.etat), _val(a.etat_remise) or _val(m.etat)),
        ])
    story.append(_table_materiels(
        ["N°", "Type", "Marque / Modèle", "N° Série / MAC", "Référence", "État"],
        rows, [1 * cm, 2.6 * cm, 4.6 * cm, 4 * cm, 2.8 * cm, 2 * cm],
    ))
    story.append(Spacer(1, 0.5 * cm))

    nom = f"{a0.employee_prenom or ''} {a0.employee_nom or ''}".strip()
    story.append(Paragraph(
        f"Je soussigné(e) <b>{nom}</b> reconnais avoir reçu de <b>CAMUSAT SENEGAL</b> le matériel "
        "désigné ci-dessus, en bon état de fonctionnement, pour un usage strictement professionnel.",
        st["body_style"]))
    story.append(Paragraph(
        "Je m'engage à en prendre soin, à signaler sans délai toute panne, perte ou vol au service "
        "informatique, et à le restituer à la fin de ma mission ou de mon contrat de travail, "
        "ou à première demande de la société.", st["body_style"]))
    story.append(Spacer(1, 0.8 * cm))
    _signatures(story, st, "L'intéressé(e)<br/><font size=8>(lu et approuvé)</font>", "Le Service Informatique")
    _pied(story)
    doc.build(story)
    return buf.getvalue()


# ═══════════════════════════════════════════════════════════════════════════════
# FICHE DE MISE AU REBUT (matériel réformé)
# ═══════════════════════════════════════════════════════════════════════════════
def generate_rebut_pdf(m, dernier_utilisateur: str | None = None) -> bytes:
    st = _build_styles()
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=1.8 * cm, bottomMargin=2 * cm,
                            title="Fiche de mise au rebut", author="Camusat Sénégal")
    story = []
    _entete(story, st)
    story.append(Paragraph(f"Dakar, le {datetime.date.today().strftime('%d/%m/%Y')}", st["date_style"]))
    story.append(Paragraph("<u><b>Objet</b></u> : Fiche de mise au rebut de matériel informatique", st["objet_style"]))

    story.append(Paragraph("<b>Matériel concerné</b>", st["body_style"]))
    story.append(_table_infos([
        ("Référence", m.reference),
        ("Type", TYPE_COURT.get(_val(m.type_materiel), _val(m.type_materiel))),
        ("Marque / Modèle", f"{m.marque} {m.modele or ''}".strip()),
        ("N° de série", m.numero_serie),
        ("Adresse MAC", m.adresse_mac),
        ("N° PO", m.numero_bon_cmd),
        ("Projet", m.projet),
        ("Date d'acquisition", m.date_acquisition.strftime("%d/%m/%Y") if m.date_acquisition else None),
        ("État constaté", ETAT_LBL.get(_val(m.etat), _val(m.etat))),
        ("Dernier utilisateur", dernier_utilisateur),
    ], st))
    story.append(Spacer(1, 0.5 * cm))

    story.append(Paragraph("<b>Motif de la mise au rebut</b>", st["body_style"]))
    motif = (m.commentaire or "").strip()
    cell = ParagraphStyle("motif", fontName="Helvetica", fontSize=9.5, leading=13)
    mt = Table([[Paragraph(motif.replace("\n", "<br/>") if motif else "<br/><br/><br/>", cell)]], colWidths=[17 * cm])
    mt.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                            ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story.append(mt)
    story.append(Spacer(1, 0.5 * cm))

    story.append(Paragraph(
        "Après constat, le matériel désigné ci-dessus est déclaré hors d'usage et non réparable "
        "dans des conditions économiques acceptables. Il est retiré de l'inventaire du parc "
        "informatique de <b>CAMUSAT SENEGAL</b> et proposé à la mise au rebut, sous réserve de "
        "l'effacement préalable de toutes les données qu'il contient.", st["body_style"]))
    story.append(Paragraph("Données effacées : &nbsp;[&nbsp;&nbsp;&nbsp;] Oui &nbsp;&nbsp;&nbsp; [&nbsp;&nbsp;&nbsp;] Non &nbsp;&nbsp;&nbsp; [&nbsp;&nbsp;&nbsp;] Sans objet", st["body_style"]))
    story.append(Spacer(1, 0.8 * cm))
    _signatures(story, st, "Le Service Informatique", "La Direction", nom_droite=None)
    _pied(story)
    doc.build(story)
    return buf.getvalue()


# ═══════════════════════════════════════════════════════════════════════════════
# ATTESTATION DE RÉCUPÉRATION (1 ou N matériels d'un même employé)
# ═══════════════════════════════════════════════════════════════════════════════
def generate_recuperation_pdf(attributions: list, date_recuperation=None) -> bytes:
    if not attributions:
        raise ValueError("Aucune attribution fournie")

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4,
        leftMargin=2.5 * cm, rightMargin=2.5 * cm,
        topMargin=2 * cm, bottomMargin=2.5 * cm,
    )

    st   = _build_styles()
    ref  = attributions[0]
    today = date_recuperation or datetime.date.today()

    story = []

    header_data = [[
        Paragraph(
            "<b>CAMUSAT SENEGAL</b><br/>"
            "00 (221) 33 865 10 01<br/>"
            "contact@camusat.com<br/>"
            "www.camusat.com",
            st["header_co"],
        ),
        Paragraph(
            "10083 Sacré Cœur 3, VDN - Immeuble<br/>"
            "Sourok 9 - 1er Etage, Dakar BP 45923,<br/>"
            "Sénégal",
            st["header_addr"],
        ),
    ]]
    ht = Table(header_data, colWidths=[9 * cm, 8 * cm])
    ht.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("PADDING", (0, 0), (-1, -1), 0)]))
    story.append(ht)
    story.append(Spacer(1, 0.3 * cm))
    story.append(HRFlowable(width="100%", thickness=2, color=RED,  spaceAfter=1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLUE, spaceAfter=8))
    story.append(Spacer(1, 0.4 * cm))

    story.append(Paragraph(
        f"Date, le {today.strftime('%d/%m/%Y') if hasattr(today, 'strftime') else today}",
        st["date_style"],
    ))
    story.append(Spacer(1, 0.3 * cm))

    story.append(Paragraph(
        "<u><b>Objet</b></u> : Attestation de récupération de matériels informatiques",
        st["objet_style"],
    ))
    story.append(Spacer(1, 0.3 * cm))

    nom_complet = f"{ref.employee_prenom or ''} {ref.employee_nom}".strip()
    story.append(Paragraph(
        f"Je soussigné(e) <b>Libasse SARR</b>, Assistant Informatique, certifie avoir récupéré "
        f"les matériels suivants de <b>{nom_complet}</b> :",
        st["body_style"],
    ))
    story.append(Spacer(1, 0.2 * cm))

    bullet_items = [
        ListItem(
            Paragraph(_mat_description(a.materiel), st["bullet_style"]),
            bulletColor=BLUE, bulletType="bullet", leftIndent=20, bulletFontSize=12,
        )
        for a in attributions if a.materiel
    ]
    story.append(ListFlowable(bullet_items, bulletType="bullet", leftIndent=10))
    story.append(Spacer(1, 0.5 * cm))

    story.append(Paragraph(
        "Le(s) matériel(s) susvisé(s) a/ont été restitué(s) et réintégré(s) au stock du parc informatique de CAMUSAT SENEGAL.",
        st["body_style"],
    ))
    story.append(Paragraph(
        "Nous vous remercions de votre collaboration.",
        st["body_style"],
    ))
    story.append(Spacer(1, 1.2 * cm))

    sig_data = [[
        Paragraph("L'intéressé(e) :", st["sig_label"]),
        Paragraph("L'Assistant Informatique", st["sig_label"]),
    ]]
    sig_table = Table(sig_data, colWidths=[8.5 * cm, 8.5 * cm])
    sig_table.setStyle(TableStyle([
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 50),
    ]))
    story.append(sig_table)

    name_data = [["", Paragraph("Libasse SARR", st["sig_name"])]]
    name_table = Table(name_data, colWidths=[8.5 * cm, 8.5 * cm])
    name_table.setStyle(TableStyle([("PADDING", (0, 0), (-1, -1), 0)]))
    story.append(name_table)

    story.append(Spacer(1, 1 * cm))
    story.append(HRFlowable(width="100%", thickness=2, color=RED,  spaceAfter=1))
    story.append(HRFlowable(width="100%", thickness=1, color=BLUE, spaceAfter=6))

    doc.build(story)
    return buf.getvalue()
