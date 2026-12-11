from sqlalchemy import Column, Integer, String, Date, DateTime, Enum, Text, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from ..database import Base


class TypeMateriel(str, enum.Enum):
    ORDINATEUR_PORTABLE = "ORDINATEUR_PORTABLE"
    ORDINATEUR_FIXE     = "ORDINATEUR_FIXE"
    ECRAN               = "ECRAN"
    SOURIS              = "SOURIS"
    CLAVIER             = "CLAVIER"
    TELEPHONE           = "TELEPHONE"
    TABLETTE            = "TABLETTE"
    IMPRIMANTE          = "IMPRIMANTE"
    SWITCH              = "SWITCH"
    ROUTEUR             = "ROUTEUR"
    ONDULEUR            = "ONDULEUR"
    AP                  = "AP"
    SERVEUR             = "SERVEUR"
    PARE_FEU            = "PARE_FEU"
    CASQUE              = "CASQUE"
    AUTRE               = "AUTRE"


class EtatMateriel(str, enum.Enum):
    NEUF         = "NEUF"
    BON          = "BON"
    USAGE        = "USAGE"
    DEFECTUEUX   = "DEFECTUEUX"


class StatutMateriel(str, enum.Enum):
    DISPONIBLE   = "DISPONIBLE"
    ATTRIBUE     = "ATTRIBUE"
    MAINTENANCE  = "MAINTENANCE"
    EN_PANNE     = "EN_PANNE"
    REFORME      = "REFORME"
    HORS_SERVICE = "HORS_SERVICE"
    VOLE         = "VOLE"


class Materiel(Base):
    __tablename__ = "materiels"

    id              = Column(Integer, primary_key=True, index=True)
    type_materiel   = Column(Enum(TypeMateriel), nullable=False)
    marque          = Column(String(100), nullable=False)
    modele          = Column(String(150), nullable=True, default="")
    numero_serie    = Column(String(100), unique=True, nullable=True)
    adresse_mac     = Column(String(50), nullable=True)
    reference       = Column(String(100), nullable=True, index=True)
    numero_bon_cmd  = Column(String(100), nullable=True)
    projet          = Column(String(100), nullable=True)
    beneficiaire_matricule = Column(String(50), nullable=True)
    beneficiaire_nom       = Column(String(100), nullable=True)
    beneficiaire_prenom    = Column(String(100), nullable=True)
    etat            = Column(Enum(EtatMateriel), default=EtatMateriel.BON)
    statut          = Column(Enum(StatutMateriel), default=StatutMateriel.DISPONIBLE, index=True)
    date_acquisition = Column(Date, nullable=True)
    description     = Column(Text, nullable=True)
    # Fichier de mise au rebut (matériel Hors Service) : nom stocké + nom d'origine
    fichier_rebut      = Column(String(255), nullable=True)
    fichier_rebut_nom  = Column(String(255), nullable=True)
    # Certificat de perte / déclaration de vol (matériel Volé)
    fichier_perte      = Column(String(255), nullable=True)
    fichier_perte_nom  = Column(String(255), nullable=True)
    # Commentaire libre (obligatoire côté interface pour un matériel En panne)
    commentaire        = Column(Text, nullable=True)
    # Business Line du bénéficiaire (reprise du fichier de suivi / import)
    business_line      = Column(String(100), nullable=True)
    created_at      = Column(DateTime(timezone=True), server_default=func.now())
    updated_at      = Column(DateTime(timezone=True), onupdate=func.now())

    attributions = relationship("Attribution", back_populates="materiel")
