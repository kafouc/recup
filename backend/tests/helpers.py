import re

from httpx import AsyncClient

from recup.email.sender import MemoryEmailSender


def last_code(outbox: MemoryEmailSender) -> str:
    """Retrouve le code à 6 chiffres dans le dernier email envoyé."""
    match = re.search(r"\b(\d{6})\b", outbox.outbox[-1].text)
    assert match, "aucun code dans l'email"
    return match.group(1)


async def login(client: AsyncClient, outbox: MemoryEmailSender, email: str = "jean@example.com") -> dict:
    """Parcours complet : demander un code, le saisir. Renvoie la réponse JSON."""
    response = await client.post("/v1/auth/code", json={"email": email})
    assert response.status_code == 202, response.text
    response = await client.post("/v1/auth/verify", json={"email": email, "code": last_code(outbox)})
    assert response.status_code == 200, response.text
    return response.json()
