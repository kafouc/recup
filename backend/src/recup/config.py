"""Configuration de l'application.

Toute la configuration vient de variables d'environnement préfixées par
``RECUP_`` (par exemple ``RECUP_DATABASE_URL``). En développement, elles
peuvent être placées dans un fichier ``.env`` à la racine de ``backend/``
(voir ``.env.example``). Ce fichier n'est jamais versionné.

Pourquoi pydantic-settings ? Chaque variable est typée et validée au
démarrage : une URL mal écrite ou un secret manquant fait échouer le
lancement tout de suite, au lieu de provoquer une erreur bizarre plus tard.
"""

from functools import cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Valeurs volontairement reconnaissables : elles ne servent qu'en local.
# Le validateur plus bas refuse de démarrer en production si elles sont encore là.
_DEV_SECRET = "dev-secret-a-changer-absolument-en-production"  # noqa: S105
# 32 octets nuls, en base64 : clé de chiffrement de développement uniquement.
_DEV_DATA_KEY = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="RECUP_",
        env_file=".env",
        extra="ignore",
    )

    # "dev" sur ton ordinateur, "test" pendant les tests automatiques,
    # "staging" pour la préproduction, "production" pour la vraie app.
    environment: Literal["dev", "test", "staging", "production"] = "dev"

    # Format "postgresql://utilisateur:motdepasse@hôte:port/base".
    # On garde l'URL "standard" ici : SQLAlchemy et procrastinate en
    # dérivent chacun le format dont ils ont besoin (voir plus bas).
    database_url: str = "postgresql://recup:recup@localhost:5432/recup"

    # Secret qui signe les jetons d'accès (JWT). Si quelqu'un l'obtient, il
    # peut se faire passer pour n'importe quel utilisateur : il vit dans le
    # gestionnaire de secrets de l'hébergeur, jamais dans le code.
    jwt_secret: str = _DEV_SECRET
    # Clé HMAC qui sert à "hacher" les emails et les codes de connexion.
    # Elle est distincte du secret JWT : une fuite de l'un ne compromet pas l'autre.
    hash_key: str = _DEV_SECRET

    access_token_minutes: int = 15
    refresh_token_days: int = 30

    login_code_minutes: int = 10  # durée de validité d'un code reçu par email
    login_code_max_attempts: int = 5  # essais avant que le code soit bloqué
    login_code_max_per_window: int = 3  # codes demandables par adresse...
    login_code_window_minutes: int = 15  # ... sur cette durée

    # Comment les emails sortants sont envoyés :
    # - "smtp" : vers un serveur SMTP (Mailpit en local, un vrai service en prod)
    # - "console" : le contenu est écrit dans les logs (dev uniquement)
    # - "memory" : gardé en mémoire (tests automatiques uniquement)
    email_backend: Literal["smtp", "console", "memory"] = "smtp"
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_use_tls: bool = False
    email_from: str = "Récup <bonjour@recup.local>"

    # Clé qui chiffre les réponses du profil et les résultats de simulation
    # dans la base (AES-256-GCM). 32 octets encodés en base64. Générer avec :
    #   python -c "import base64, os; print(base64.b64encode(os.urandom(32)).decode())"
    # Perdre cette clé = perdre ces données : elle se sauvegarde à part.
    data_encryption_key: str = _DEV_DATA_KEY

    # Service OpenFisca (calcul des aides). En local : docker compose, port 5001.
    openfisca_url: str = "http://localhost:5001"
    openfisca_timeout_seconds: float = 20.0
    # API officielle des communes (code postal -> code commune INSEE), gratuite.
    geo_api_url: str = "https://geo.api.gouv.fr"

    # --- Lecture des emails par une IA (voir recup/extraction/, docs/adr/0009) ---
    # "none" : pas de lecture (les emails restent seulement triés).
    # "ollama" : modèle local gratuit, rien ne sort de la machine.
    extraction_provider: Literal["none", "ollama"] = "none"
    # Ollama sur ton ordinateur. Depuis Docker : http://host.docker.internal:11434
    ollama_url: str = "http://localhost:11434"
    # ~5 Go, tient dans 16 Go de RAM. Autre choix : "mistral:7b", "llama3.1:8b".
    ollama_model: str = "qwen2.5:7b"
    # Sans carte graphique, un email peut prendre une minute.
    extraction_timeout_seconds: float = 240.0
    extraction_context_tokens: int = 8192
    # Emails lus par passage du worker (une fois par minute).
    extraction_batch_size: int = 3
    # Au-delà, le texte est coupé (et c'est noté) : ~3 000 jetons.
    extraction_max_chars: int = 12_000

    # --- Emails transférés (voir recup/inbound/ et docs/adr/0008) ----------
    # Adresse donnée à chaque utilisateur ; {token} est remplacé par son code
    # personnel. Phase de test : une boîte Gmail gratuite avec le "+" de Gmail,
    # ex. "recup.test.ton.nom+{token}@gmail.com". Plus tard : "{token}@in.recup.app".
    inbound_address_template: str = "inbox+{token}@recup.local"
    # Boîte relevée en IMAP par le worker. Vide = relève désactivée (en local,
    # on injecte des emails avec `python -m recup.inbound.cli inject`).
    inbound_imap_host: str | None = None
    inbound_imap_port: int = 993
    inbound_imap_username: str | None = None
    # Pour Gmail : un "mot de passe d'application", jamais le vrai mot de passe.
    inbound_imap_password: str | None = None
    # Serveur dont on croit l'en-tête Authentication-Results (SPF, DKIM, DMARC),
    # ex. "mx.google.com". Vide = pas de vérification (développement uniquement).
    inbound_trusted_authserv_id: str | None = None
    # L'email brut est effacé au bout de ce délai (les infos utiles sont extraites avant).
    inbound_raw_retention_days: int = 7
    inbound_max_bytes: int = 10_000_000  # au-delà (grosses pièces jointes), refusé

    # Laisser vide pour désactiver Sentry (cas par défaut en local).
    sentry_dsn: str | None = None

    # Origines autorisées à appeler l'API depuis un navigateur (CORS).
    # L'app mobile n'est pas concernée ; utile plus tard pour un site web.
    cors_origins: list[str] = Field(default_factory=list)

    @property
    def sqlalchemy_url(self) -> str:
        """URL au format attendu par SQLAlchemy avec le pilote psycopg (v3)."""
        return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)

    @model_validator(mode="after")
    def _refuse_unsafe_production(self) -> "Settings":
        """Empêche de lancer la préproduction ou la production avec des réglages de dev."""
        if self.environment in ("staging", "production"):
            if _DEV_SECRET in (self.jwt_secret, self.hash_key):
                raise ValueError("jwt_secret et hash_key doivent être définis hors dev.")
            if len(self.jwt_secret) < 32 or len(self.hash_key) < 32:
                raise ValueError("jwt_secret et hash_key doivent faire au moins 32 caractères.")
            if self.data_encryption_key == _DEV_DATA_KEY:
                raise ValueError("data_encryption_key doit être défini hors dev.")
            if self.email_backend != "smtp":
                raise ValueError("Seul email_backend=smtp est autorisé hors dev.")
            if self.inbound_imap_host and not self.inbound_trusted_authserv_id:
                raise ValueError("inbound_trusted_authserv_id est obligatoire hors dev (anti-usurpation).")
        if "{token}" not in self.inbound_address_template:
            raise ValueError("inbound_address_template doit contenir {token}.")
        return self


@cache
def get_settings() -> Settings:
    """Renvoie la configuration, lue une seule fois par processus."""
    return Settings()
