"""Limpa e reconcilia os arquivos do case do tribunal.

Uso:
    python solucao/limpar_dados.py

Os arquivos originais nunca são alterados. A saída fica em dados/saida.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


CNJ_DIGITS = re.compile(r"^\d{20}$")
CNJ_FORMATTED = re.compile(r"^\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}$")
CENT = Decimal("0.01")


def get_timezone(name: str):
    """Retorna o fuso configurado sem exigir pacote externo de timezones."""
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError:
        if name == "America/Sao_Paulo":
            return timezone(timedelta(hours=-3), name="America/Sao_Paulo")
        raise


def canonical_process(value: object) -> str:
    """Retorna o número CNJ em formato canônico ou levanta ValueError."""
    raw = "" if value is None else str(value).strip()
    digits = re.sub(r"\D", "", raw)
    if CNJ_FORMATTED.fullmatch(raw) and len(digits) == 20:
        return raw
    if CNJ_DIGITS.fullmatch(digits):
        return f"{digits[:7]}-{digits[7:9]}.{digits[9:13]}.{digits[13]}.{digits[14:16]}.{digits[16:]}"
    raise ValueError(f"processo inválido: {value!r}")


def normalized_text(value: object) -> str:
    text = "" if value is None else str(value)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(char for char in text if not unicodedata.combining(char))
    return " ".join(text.upper().split())


def parse_money(value: object) -> Decimal:
    if value is None or str(value).strip() == "":
        raise ValueError("valor ausente")
    if isinstance(value, (int, float, Decimal)):
        number = Decimal(str(value))
    else:
        raw = str(value).strip()
        if "," in raw:
            raw = raw.replace(".", "").replace(",", ".")
        number = Decimal(raw)
    return number.quantize(CENT, rounding=ROUND_HALF_UP)


def parse_date(value: object) -> date:
    raw = "" if value is None else str(value).strip()
    if not raw:
        raise ValueError("data ausente")
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"data inválida: {value!r}")


def parse_datetime(value: object, local_zone: str = "America/Sao_Paulo") -> datetime:
    raw = "" if value is None else str(value).strip()
    if not raw:
        raise ValueError("data/hora ausente")
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    parsed = datetime.fromisoformat(raw)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=get_timezone(local_zone))
    return parsed.astimezone(get_timezone(local_zone))


def presentation_date(value: object, local_zone: str = "America/Sao_Paulo") -> date:
    raw = "" if value is None else str(value).strip()
    if "T" in raw:
        return parse_datetime(raw, local_zone).date()
    return parse_date(raw)


def payment_deadline(presented: date) -> date:
    cutoff = date(presented.year, 4, 2)
    year = presented.year + (1 if presented <= cutoff else 2)
    return date(year, 12, 31)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def read_csv_flexible(path: Path) -> list[dict[str, str]]:
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1252")
    first_line = text.splitlines()[0] if text.splitlines() else ""
    delimiter = ";" if first_line.count(";") > first_line.count(",") else ","
    return list(csv.DictReader(text.splitlines(), delimiter=delimiter))


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def clean_presentations(rows: list[dict], local_zone: str, report: dict) -> dict[str, dict]:
    result = {}
    for index, row in enumerate(rows, start=1):
        try:
            process = canonical_process(row.get("processo"))
            presented = presentation_date(row.get("apresentado_em"), local_zone)
        except ValueError as exc:
            report["rejeitados"].append({"arquivo": "apresentacoes.json", "registro": index, "motivo": str(exc)})
            continue
        result[process] = {"processo": process, "apresentado_em": presented.isoformat()}
    return result


def clean_payments(rows: list[dict], local_zone: str, report: dict) -> list[dict]:
    candidates = {}
    for index, row in enumerate(rows, start=1):
        event_id = str(row.get("evento_id") or "").strip()
        try:
            if not event_id:
                raise ValueError("evento_id ausente")
            process = canonical_process(row.get("processo"))
            amount = parse_money(row.get("valor"))
            if amount <= 0:
                raise ValueError("valor deve ser maior que zero")
            payment_date = parse_date(row.get("data_pagamento"))
            kind = str(row.get("tipo") or "").strip().lower()
            if kind not in {"pagamento", "estorno"}:
                raise ValueError(f"tipo inválido: {kind!r}")
            updated = parse_datetime(row.get("atualizado_em"), local_zone)
        except ValueError as exc:
            report["rejeitados"].append({"arquivo": "pagamentos.json", "registro": index, "evento_id": event_id, "motivo": str(exc)})
            continue
        candidate = {
            "evento_id": event_id,
            "processo": process,
            "valor": f"{amount:.2f}",
            "tipo": kind,
            "data_pagamento": payment_date.isoformat(),
            "atualizado_em": updated.isoformat(),
            "_updated": updated,
            "_registro": index,
        }
        previous = candidates.get(event_id)
        if previous is None:
            candidates[event_id] = candidate
        elif previous["processo"] == candidate["processo"] and previous["valor"] == candidate["valor"] and previous["tipo"] == candidate["tipo"] and previous["data_pagamento"] == candidate["data_pagamento"] and previous["atualizado_em"] == candidate["atualizado_em"]:
            report["duplicados"].append({"evento_id": event_id, "registro_descartado": index, "registro_original": previous["_registro"], "motivo": "evento idêntico repetido"})
        else:
            chosen = candidate if candidate["_updated"] >= previous["_updated"] else previous
            discarded = previous if chosen is candidate else candidate
            candidates[event_id] = chosen
            report["conflitos_resolvidos"].append({"evento_id": event_id, "mantido": chosen["_registro"], "descartado": discarded["_registro"], "motivo": "mantida a versão com atualizado_em mais recente"})
    cleaned = []
    for row in sorted(candidates.values(), key=lambda item: item["evento_id"]):
        row.pop("_updated")
        row.pop("_registro")
        cleaned.append(row)
    return cleaned


def reconcile(tribunal: list[dict], hub: list[dict], presentations: dict[str, dict], report: dict) -> tuple[list[dict], list[dict]]:
    tribunal_by_process = {}
    for index, row in enumerate(tribunal, start=2):
        try:
            process = canonical_process(row.get("numero_processo"))
            amount = parse_money(row.get("valor_face"))
        except ValueError as exc:
            report["rejeitados"].append({"arquivo": "tribunal.csv", "registro": index, "motivo": str(exc)})
            continue
        tribunal_by_process[process] = {"processo": process, "ente": str(row.get("ente_devedor") or "").strip(), "valor_face": amount}

    hub_by_process = {}
    for index, row in enumerate(hub, start=2):
        try:
            process = canonical_process(row.get("processo"))
            amount = parse_money(row.get("valor_face"))
        except ValueError as exc:
            report["rejeitados"].append({"arquivo": "hub.csv", "registro": index, "motivo": str(exc)})
            continue
        hub_by_process[process] = {"processo": process, "ente": str(row.get("ente") or "").strip(), "valor_face": amount, "prazo_hub": str(row.get("prazo_pagamento") or "").strip()}

    all_processes = sorted(set(tribunal_by_process) | set(hub_by_process))
    reconciliation = []
    base = []
    for process in all_processes:
        tribunal_row = tribunal_by_process.get(process)
        hub_row = hub_by_process.get(process)
        issues = []
        if tribunal_row is None:
            issues.append("ausente_no_tribunal")
        if hub_row is None:
            issues.append("ausente_no_hub")
        if tribunal_row and hub_row:
            if normalized_text(tribunal_row["ente"]) != normalized_text(hub_row["ente"]):
                issues.append("ente_divergente")
            if tribunal_row["valor_face"] != hub_row["valor_face"]:
                issues.append("valor_face_divergente")
        presentation = presentations.get(process)
        deadline = payment_deadline(date.fromisoformat(presentation["apresentado_em"])) if presentation else None
        if hub_row and deadline and hub_row["prazo_hub"] != deadline.isoformat():
            issues.append("prazo_divergente")
        reconciliation.append({"processo": process, "status": ";".join(issues) if issues else "ok", "ente_tribunal": tribunal_row["ente"] if tribunal_row else "", "ente_hub": hub_row["ente"] if hub_row else "", "valor_tribunal": f"{tribunal_row['valor_face']:.2f}" if tribunal_row else "", "valor_hub": f"{hub_row['valor_face']:.2f}" if hub_row else "", "prazo_calculado": deadline.isoformat() if deadline else "", "prazo_hub": hub_row["prazo_hub"] if hub_row else ""})
        if presentation or tribunal_row:
            base.append({"numero_processo": process, "ente_devedor": tribunal_row["ente"] if tribunal_row else (hub_row["ente"] if hub_row else ""), "valor_face": f"{tribunal_row['valor_face']:.2f}" if tribunal_row else (f"{hub_row['valor_face']:.2f}" if hub_row else ""), "apresentado_em": presentation["apresentado_em"] if presentation else "", "prazo_pagamento": deadline.isoformat() if deadline else ""})
    report["reconciliacao"] = reconciliation
    return base, reconciliation


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entrada", type=Path, default=Path(__file__).parent.parent / "original" / "dados")
    parser.add_argument("--saida", type=Path, default=Path(__file__).parent / "dados_saida")
    parser.add_argument("--timezone", default="America/Sao_Paulo")
    args = parser.parse_args()
    args.saida.mkdir(parents=True, exist_ok=True)

    report = {"premissas": [f"datas com horário convertidas para {args.timezone}", "evento_id conflitante: mantida a versão com atualizado_em mais recente", "estorno permanece positivo no arquivo e reduz o líquido no resumo"], "rejeitados": [], "duplicados": [], "conflitos_resolvidos": [], "reconciliacao": []}
    presentations = clean_presentations(read_json(args.entrada / "apresentacoes.json"), args.timezone, report)
    payments = clean_payments(read_json(args.entrada / "pagamentos.json"), args.timezone, report)
    tribunal = read_csv_flexible(args.entrada / "tribunal.csv")
    hub = read_csv_flexible(args.entrada / "hub.csv")
    base, reconciliation = reconcile(tribunal, hub, presentations, report)

    write_csv(args.saida / "precatorios_limpos.csv", base, ["numero_processo", "ente_devedor", "valor_face", "apresentado_em", "prazo_pagamento"])
    write_csv(args.saida / "pagamentos_validos.csv", payments, ["evento_id", "processo", "valor", "tipo", "data_pagamento", "atualizado_em"])
    write_csv(args.saida / "reconciliacao.csv", reconciliation, ["processo", "status", "ente_tribunal", "ente_hub", "valor_tribunal", "valor_hub", "prazo_calculado", "prazo_hub"])

    totals = defaultdict(Decimal)
    for row in payments:
        signed = Decimal(row["valor"]) * (-1 if row["tipo"] == "estorno" else 1)
        totals[row["processo"]] += signed
    report["pagamentos_liquidos"] = {process: f"{amount:.2f}" for process, amount in sorted(totals.items())}
    report["resumo"] = {"precatorios_saida": len(base), "pagamentos_validos": len(payments), "rejeitados": len(report["rejeitados"]), "duplicados": len(report["duplicados"]), "conflitos_resolvidos": len(report["conflitos_resolvidos"]), "divergencias_reconciliacao": sum(1 for row in reconciliation if row["status"] != "ok")}
    (args.saida / "relatorio_limpeza.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report["resumo"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
