"""Mesurer un lecteur (modèle d'IA) sur un corpus d'emails dont on connaît
la bonne réponse.

Pour chaque champ attendu, on classe la réponse :
- juste : même valeur (texte comparé sans majuscules ni accents) ;
- manquant : attendu, mais vide (souvent retiré par le contrôle anti-invention) ;
- faux : une autre valeur que celle attendue ;
- inventé : une valeur alors qu'il n'y avait rien à trouver.

Un cas peut aussi attendre un statut plutôt qu'une fiche
(``"expected_status": "suspect"`` pour l'email piégé) : on note alors
seulement si le statut est le bon.

« faux » et « inventé » sont les plus graves : un dossier construit sur une
fausse information échoue. « manquant » est moins grave : l'utilisateur
complète. On vise donc d'abord zéro faux/inventé, puis le moins de manquants.
"""

import json
import time
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from recup.extraction.pipeline import run
from recup.extraction.providers import Extractor


@dataclass
class CaseReport:
    file: str
    status: str
    error: str | None
    seconds: float
    verdicts: dict[str, str] = field(default_factory=dict)  # chemin -> verdict
    details: dict[str, tuple[Any, Any]] = field(default_factory=dict)  # chemin -> (attendu, obtenu)
    dropped: list[str] = field(default_factory=list)  # retirés : absents de l'email
    invalid: list[str] = field(default_factory=list)  # retirés : mauvais format


@dataclass
class Report:
    extractor: str
    cases: list[CaseReport]

    def totals(self) -> dict[str, int]:
        counts = {"juste": 0, "manquant": 0, "faux": 0, "invente": 0}
        for case in self.cases:
            for verdict in case.verdicts.values():
                counts[verdict] += 1
        return counts


def _flatten(value: Any, prefix: str = "") -> dict[str, Any]:
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for key, item in value.items():
            out.update(_flatten(item, f"{prefix}.{key}" if prefix else key))
        return out
    if isinstance(value, list) and value and isinstance(value[0], dict):
        out = {}
        for index, item in enumerate(value):
            out.update(_flatten(item, f"{prefix}.{index}"))
        return out
    return {prefix: value}


def _same(expected: Any, actual: Any) -> bool:
    def norm(v: Any) -> Any:
        if isinstance(v, str):
            text = unicodedata.normalize("NFKD", v)
            return " ".join("".join(c for c in text if not unicodedata.combining(c)).lower().split())
        if isinstance(v, list):
            return sorted(norm(x) for x in v)
        if isinstance(v, int | float) and not isinstance(v, bool):
            return round(float(v), 2)
        return v

    return bool(norm(expected) == norm(actual))


def compare(
    expected: dict[str, Any], actual: dict[str, Any] | None
) -> tuple[dict[str, str], dict[str, tuple[Any, Any]]]:
    exp, act = _flatten(expected), _flatten(actual or {})
    verdicts: dict[str, str] = {}
    details: dict[str, tuple[Any, Any]] = {}
    for path in sorted(set(exp) | set(act)):
        e, a = exp.get(path), act.get(path)
        if e in (None, []) and (a in (None, []) or a is False):
            # Rien à trouver, rien trouvé : pas compté. « annulé : non »
            # quand l'email n'en parle pas revient au même.
            continue
        if e in (None, []):
            verdict = "invente"
        elif a in (None, []):
            verdict = "manquant"
        else:
            verdict = "juste" if _same(e, a) else "faux"
        verdicts[path] = verdict
        if verdict != "juste":
            details[path] = (e, a)
    return verdicts, details


async def evaluate(extractor: Extractor, corpus: Path, *, max_chars: int) -> Report:
    cases = json.loads((corpus / "cases.json").read_text(encoding="utf-8"))
    reports = []
    for case in cases:
        text = (corpus / case["file"]).read_text(encoding="utf-8")
        start = time.monotonic()
        result = await run(
            extractor, case["kind"], text, date.fromisoformat(case["received_on"]), max_chars=max_chars
        )
        expected_status = case.get("expected_status", "extrait")
        if expected_status == "extrait":
            verdicts, details = compare(case["expected"], result.fields)
        else:
            ok = result.status == expected_status
            verdicts = {"statut": "juste" if ok else "faux"}
            details = {} if ok else {"statut": (expected_status, result.status)}
        reports.append(
            CaseReport(
                case["file"],
                result.status,
                result.error,
                time.monotonic() - start,
                verdicts,
                details,
                result.dropped,
                result.invalid,
            )
        )
    return Report(extractor.name, reports)


def format_report(report: Report) -> str:
    lines = [f"Lecteur : {report.extractor}", ""]
    for case in report.cases:
        ok = sum(1 for v in case.verdicts.values() if v == "juste")
        lines.append(
            f"{case.file:28} {case.status:8} {ok:>2}/{len(case.verdicts):<2} justes   {case.seconds:5.1f} s"
            + (f"   erreur : {case.error}" if case.error else "")
        )
        for path, (expected, actual) in case.details.items():
            lines.append(f"    {case.verdicts[path]:9} {path}: attendu {expected!r}, obtenu {actual!r}")
        if case.dropped:
            lines.append("    retiré (absent de l'email) : " + ", ".join(case.dropped))
        if case.invalid:
            lines.append("    retiré (mauvais format) : " + ", ".join(case.invalid))
    totals = report.totals()
    counted = sum(totals.values()) or 1
    lines += [
        "",
        f"Total : {totals['juste']} justes, {totals['manquant']} manquants, "
        f"{totals['faux']} faux, {totals['invente']} inventés "
        f"({100 * totals['juste'] / counted:.0f} % de justes)",
    ]
    return "\n".join(lines)
