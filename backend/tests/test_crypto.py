import base64
import os

import pytest
from cryptography.exceptions import InvalidTag

from recup.core.crypto import FieldCipher


def _key() -> str:
    return base64.b64encode(os.urandom(32)).decode()


def test_round_trip() -> None:
    cipher = FieldCipher(_key())
    value = {"loyer": 550, "texte": "é à ü"}
    blob = cipher.encrypt_json(value, associated_data="profile:1")
    assert cipher.decrypt_json(blob, associated_data="profile:1") == value


def test_ciphertext_does_not_contain_plaintext_and_is_randomized() -> None:
    cipher = FieldCipher(_key())
    first = cipher.encrypt_json({"revenu": 123456}, associated_data="a")
    second = cipher.encrypt_json({"revenu": 123456}, associated_data="a")
    assert b"123456" not in first
    assert first != second  # nonce aléatoire à chaque chiffrement


def test_associated_data_binds_blob_to_its_owner() -> None:
    """Copier le profil chiffré d'Alice sur la ligne de Bob ne doit pas marcher."""
    cipher = FieldCipher(_key())
    blob = cipher.encrypt_json({"x": 1}, associated_data="profile:alice")
    with pytest.raises(InvalidTag):
        cipher.decrypt_json(blob, associated_data="profile:bob")


def test_wrong_key_fails() -> None:
    blob = FieldCipher(_key()).encrypt_json({"x": 1}, associated_data="a")
    with pytest.raises(InvalidTag):
        FieldCipher(_key()).decrypt_json(blob, associated_data="a")


def test_rejects_short_key() -> None:
    with pytest.raises(ValueError):
        FieldCipher(base64.b64encode(b"trop court").decode())
