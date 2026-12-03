"""The verification of a person (KYC) or of a business (KYB) (`client.identity`): the values its questionnaire and its
documents take, and what its methods accept."""

from __future__ import annotations

from typing import Final, NotRequired, TypedDict

from bitgen._support.constants import ConstantsMeta
from bitgen.models.customer import Identity, UserRef


class IdentityDocument(metaclass=ConstantsMeta):
    """The documents of an identity file — what `client.identity.upload()` sends and `client.identity.document()` reads.
    KYC: `IDENTITY`, `RESIDENCY`; KYB: `KBIS`, `STATUS`, `DOMICILIATION`, `RBE`"""

    IDENTITY: Final = "identity"
    """A passport, or an identity card recto and verso — `IdentityDocumentType`"""
    RESIDENCY: Final = "residency"
    """A proof of address"""
    KBIS: Final = "kbis"
    """The registration extract of the business"""
    STATUS: Final = "status"
    """The articles of association"""
    DOMICILIATION: Final = "domiciliation"
    """The proof of the address of the registered office"""
    RBE: Final = "rbe"
    """The register of beneficial owners"""

    VALUES: Final[tuple[str, ...]] = (IDENTITY, RESIDENCY, KBIS, STATUS, DOMICILIATION, RBE)
    """Every value, in the order of the contract"""


class IdentityDocumentType(metaclass=ConstantsMeta):
    """The proof of identity a person gives — `documentType` of the `IDENTITY` document"""

    PASSPORT: Final = "passport"
    """One file: `passport`"""
    ID: Final = "id"
    """An identity card, two files: `recto` and `verso`"""

    VALUES: Final[tuple[str, ...]] = (PASSPORT, ID)
    """Every value, in the order of the contract"""


class IdentityRenewal(metaclass=ConstantsMeta):
    """What `client.identity.renew()` did"""

    RESET: Final = "reset"
    """The file was emptied and starts again: the person is not verified until it is validated anew"""
    REQUESTED: Final = "requested"
    """A request went to the compliance of the organization, which decides"""

    VALUES: Final[tuple[str, ...]] = (RESET, REQUESTED)
    """Every value, in the order of the contract"""


class IncomeSource(metaclass=ConstantsMeta):
    """The main source of income of a person — `source_income` of the KYC questionnaire"""

    SALARY: Final = "salary"
    SELF_EMPLOYED: Final = "self_employed"
    RENTAL_INCOME: Final = "rental_income"
    INVESTMENTS: Final = "investments"
    PENSION: Final = "pension"
    INHERITANCE: Final = "inheritance"
    SOCIAL_BENEFITS: Final = "social_benefits"
    OTHER: Final = "other"

    VALUES: Final[tuple[str, ...]] = (
        SALARY,
        SELF_EMPLOYED,
        RENTAL_INCOME,
        INVESTMENTS,
        PENSION,
        INHERITANCE,
        SOCIAL_BENEFITS,
        OTHER,
    )
    """Every value, in the order of the contract"""


class NetIncome(metaclass=ConstantsMeta):
    """The net income bracket of a person — `net_income` of the KYC questionnaire"""

    UNDER_15000: Final = "under_15000"
    FROM_15000_TO_25000: Final = "from_15000_to_25000"
    FROM_25000_TO_40000: Final = "from_25000_to_40000"
    FROM_40000_TO_60000: Final = "from_40000_to_60000"
    FROM_60000_TO_100000: Final = "from_60000_to_100000"
    OVER_100000: Final = "over_100000"

    VALUES: Final[tuple[str, ...]] = (
        UNDER_15000,
        FROM_15000_TO_25000,
        FROM_25000_TO_40000,
        FROM_40000_TO_60000,
        FROM_60000_TO_100000,
        OVER_100000,
    )
    """Every value, in the order of the contract"""


class CryptoExperience(metaclass=ConstantsMeta):
    """The experience of a person with crypto-assets — `experience` of the KYC questionnaire"""

    NEVER: Final = "never"
    LESS_THAN_1_YEAR: Final = "less_than_1_year"
    FROM_1_TO_3_YEARS: Final = "from_1_to_3_years"
    OVER_3_YEARS: Final = "over_3_years"

    VALUES: Final[tuple[str, ...]] = (NEVER, LESS_THAN_1_YEAR, FROM_1_TO_3_YEARS, OVER_3_YEARS)
    """Every value, in the order of the contract"""


class BusinessActivity(metaclass=ConstantsMeta):
    """The activity of a business — `activity` of the KYB questionnaire; `NONE` when none of the others applies — a
    string"""

    NONE: Final = "none"
    LAWYERS: Final = "lawyers"
    REAL_ESTATE: Final = "real_estate"
    CONSTRUCTION_PUBLIC_WORKS: Final = "construction_public_works"
    CHARM_INDUSTRY: Final = "charm_industry"
    DEFENSE_INDUSTRY: Final = "defense_industry"
    LUXURY_INDUSTRY: Final = "luxury_industry"
    DIAMOND_DEALER_PRECIOUS_METALS: Final = "diamond_dealer_precious_metals"
    GAMBLING: Final = "gambling"
    JEWELRY: Final = "jewelry"
    ART_MARKET_ANTIQUE_DEALER: Final = "art_market_antique_dealer"
    ENERGY: Final = "energy"
    OFFSHORE_SERVICE: Final = "offshore_service"
    HOTELS_RESTAURANTS: Final = "hotels_restaurants"
    TOBACCO: Final = "tobacco"
    CHEMICAL_INDUSTRY: Final = "chemical_industry"
    WEAPONS_DEFENSE_SECTOR: Final = "weapons_defense_sector"
    SHELL_BANK: Final = "shell_bank"
    NUCLEAR_MATERIAL_AND_ATOMIC_ENRICHMENT: Final = "nuclear_material_and_atomic_enrichment"
    ANONYMOUS_PAYMENT_METHODS: Final = "anonymous_payment_methods"
    MINING_OR_EXTRACTIVE_INDUSTRIES: Final = "mining_or_extractive_industries"
    RELIGIOUS_OR_POLITICAL_ACTIVITIES: Final = "religious_or_political_activities"
    EMBASSIES_CONSULATES: Final = "embassies_consulates"
    DOMICILIATION_SERVICES: Final = "domiciliation_services"
    NGOS_AND_ASSOCIATIONS: Final = "ngos_and_associations"

    VALUES: Final[tuple[str, ...]] = (
        NONE,
        LAWYERS,
        REAL_ESTATE,
        CONSTRUCTION_PUBLIC_WORKS,
        CHARM_INDUSTRY,
        DEFENSE_INDUSTRY,
        LUXURY_INDUSTRY,
        DIAMOND_DEALER_PRECIOUS_METALS,
        GAMBLING,
        JEWELRY,
        ART_MARKET_ANTIQUE_DEALER,
        ENERGY,
        OFFSHORE_SERVICE,
        HOTELS_RESTAURANTS,
        TOBACCO,
        CHEMICAL_INDUSTRY,
        WEAPONS_DEFENSE_SECTOR,
        SHELL_BANK,
        NUCLEAR_MATERIAL_AND_ATOMIC_ENRICHMENT,
        ANONYMOUS_PAYMENT_METHODS,
        MINING_OR_EXTRACTIVE_INDUSTRIES,
        RELIGIOUS_OR_POLITICAL_ACTIVITIES,
        EMBASSIES_CONSULATES,
        DOMICILIATION_SERVICES,
        NGOS_AND_ASSOCIATIONS,
    )
    """Every value, in the order of the contract"""


class KycSurvey(TypedDict):
    """The KYC questionnaire of a person — the API judges the values, the constant classes list the ones it knows"""

    source_income: str
    """`IncomeSource`"""
    net_income: str
    """`NetIncome`"""
    experience: str
    """`CryptoExperience`"""
    european_residency: NotRequired[bool]
    """Default `False`"""
    ppe: NotRequired[bool]
    """Politically exposed person — default `False`"""
    ppp: NotRequired[bool]
    """Relative of a politically exposed person — default `False`"""


class KybSurvey(TypedDict):
    """The KYB questionnaire of a business"""

    activity: str
    """`BusinessActivity`"""


class IdentityFile(TypedDict):
    """A file sent with a document: PNG, JPEG or PDF, its content in base64"""

    data: str
    """The content of the file, in base64 — without a `data:` prefix"""
    extension: str
    """`png`, `jpg`, `jpeg` or `pdf`, matching the content"""


IdentityRef = UserRef | Identity
"""An identity file as accepted by `client.identity`: the uuid of a person or one of their models — their KYC file — or
the uuid of a file or an `Identity` — a KYC file, or the KYB file of a business (`business[].identity`)"""
