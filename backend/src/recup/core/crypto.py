"""Chiffrement des données sensibles stockées en base.

Pourquoi chiffrer alors que la base est déjà protégée ? Parce qu'une base
fuit rarement "en direct" : ce sont plutôt une sauvegarde mal rangée, une
copie faite pour déboguer, un accès en lecture trop large. Avec le
chiffrement applicatif, ces copies ne contiennent que du charabia tant que
la clé (stockée ailleurs, dans le gestionnaire de secrets) n'a pas fuité.

Algorithme : AES-256-GCM. Il chiffre ET garantit que personne n'a modifié la
donnée (sinon le déchiffrement échoue). Chaque valeur reçoit un "nonce"
aléatoire de 12 octets : chiffrer deux fois la même valeur donne deux
résultats différents.

Format stocké : ``b"k1" + nonce (12 octets) + texte chiffré``. Le préfixe
``k1`` identifie la clé : le jour où on change de clé ("rotation"), on
ajoutera ``k2`` et on saura laquelle utiliser pour relire chaque valeur.

``associated_data`` lie le texte chiffré à son propriétaire (l'id de
l'utilisateur) : copier le profil chiffré de quelqu'un sur la ligne d'un
autre utilisateur le rend illisible.
"""

import base64
import json
import os
from typing import Any

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_KEY_ID = b"k1"
_NONCE_SIZE = 12


class FieldCipher:
    def __init__(self, base64_key: str) -> None:
        key = base64.b64decode(base64_key)
        if len(key) != 32:
            raise ValueError("La clé de chiffrement doit faire 32 octets (256 bits).")
        self._aead = AESGCM(key)

    def encrypt_json(self, value: Any, *, associated_data: str) -> bytes:
        plaintext = json.dumps(value, separators=(",", ":"), sort_keys=True).encode()
        nonce = os.urandom(_NONCE_SIZE)
        return _KEY_ID + nonce + self._aead.encrypt(nonce, plaintext, associated_data.encode())

    def decrypt_json(self, blob: bytes, *, associated_data: str) -> Any:
        if blob[:2] != _KEY_ID:
            raise ValueError("Clé de chiffrement inconnue.")
        nonce, ciphertext = blob[2 : 2 + _NONCE_SIZE], blob[2 + _NONCE_SIZE :]
        return json.loads(self._aead.decrypt(nonce, ciphertext, associated_data.encode()))
