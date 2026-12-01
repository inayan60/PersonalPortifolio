"""Bounded collection and lossless movement normalization for the study notebooks."""
from __future__ import annotations

import time
from collections.abc import Iterable

import pandas as pd
import requests

BASE_URL = "https://transparencia.joinville.sc.gov.br/epublica-portal/rest/joinville/api/v1/"


def parse_records(payload: object) -> list[dict]:
    """Validate the known envelope; never silently treat an API error as no data."""
    if not isinstance(payload, dict) or not isinstance(payload.get("registros"), list):
        raise ValueError("Resposta incompatível: esperado objeto com lista registros")
    if payload.get("has_more") or payload.get("hasMore") or payload.get("proximaPagina"):
        raise ValueError("Resposta paginada: implemente paginação antes de analisar")
    result = []
    for wrapper in payload["registros"]:
        if not isinstance(wrapper, dict) or not isinstance(wrapper.get("registro"), dict):
            raise ValueError("Registro incompatível com o contrato conhecido")
        result.append(wrapper["registro"])
    for key in ("total", "totalRegistros", "totalElements"):
        if key in payload and int(payload[key]) > len(result):
            raise ValueError("Resposta incompleta: total excede registros recebidos")
    return result


def collect(endpoint: str, years: Iterable[int], units: Iterable[int], *,
            allow_network: bool = False, max_requests: int = 2,
            session=None, pause: float = 1.0) -> pd.DataFrame:
    """No network by default; bounded requests, timeout and explicit failure.

    No retries, parallelism or implicit fallback between different endpoints.
    Unit coverage/pagination must be reconciled with the portal by the analyst.
    """
    if not allow_network:
        raise RuntimeError("Coleta desabilitada. Leia docs/joinville.md antes de autorizar.")
    if endpoint not in {"despesaOrcamentaria", "despesa"}:
        raise ValueError("Endpoint não permitido")
    years, units = list(years), list(units)
    if not years or not units or len(set(years)) != len(years) or len(set(units)) != len(units):
        raise ValueError("Anos/unidades devem ser não vazios e sem duplicatas")
    if any(not isinstance(y, int) or not 2021 <= y <= 2025 for y in years):
        raise ValueError("Período do estudo: 2021–2025")
    if any(not isinstance(u, int) or u < 0 for u in units):
        raise ValueError("Código de unidade inválido")
    if 0 in units and len(units) > 1:
        raise ValueError("Unidade 0 pode representar agregado; não combine sem reconciliação")
    if len(years) * len(units) > max_requests:
        raise ValueError("Coleta excede orçamento de requisições explícito")
    client = session or requests.Session()
    frames = []
    try:
        for year in years:
            for unit in units:
                params = {"periodo_inicial": f"01/{year}",
                          "periodo_final": f"08/{year}" if year == 2025 else f"12/{year}",
                          "codigo_unidade": unit}
                response = client.get(BASE_URL + endpoint, params=params, timeout=(5, 30))
                response.raise_for_status()
                records = parse_records(response.json())
                if records:
                    frame = pd.json_normalize(records)
                    frame["codigo_unidade"] = unit
                    frame["exercicio"] = year
                    frame["endpoint_origem"] = endpoint
                    frames.append(frame)
                time.sleep(max(1.0, pause))
    finally:
        if session is None:
            client.close()
    if not frames:
        raise ValueError("Nenhum registro: confirme período/unidade e contrato da API")
    return pd.concat(frames, ignore_index=True)


def normalize_movements(frame: pd.DataFrame) -> pd.DataFrame:
    """Preserve every movement and its parent's dimensions, without index joins."""
    if "listMovimentos" not in frame:
        raise ValueError("Resposta sem listMovimentos; conferir endpoint e contrato")
    rows = []
    for parent in frame.to_dict("records"):
        movements = parent.pop("listMovimentos")
        if not isinstance(movements, list):
            raise ValueError("listMovimentos deve ser uma lista")
        for movement in movements:
            if not isinstance(movement, dict):
                raise ValueError("Movimento deve ser objeto")
            if set(parent).intersection(movement):
                raise ValueError("Colisão entre campos de movimento e registro pai")
            rows.append({**parent, **movement})
    if not rows:
        raise ValueError("Nenhum movimento no recorte")
    result = pd.DataFrame(rows)
    required = {"dataMovimento", "valorMovimento", "tipoMovimento"}
    if not required.issubset(result.columns):
        raise ValueError("Movimentos sem campos de data, valor ou tipo")
    result["dataMovimento"] = pd.to_datetime(result["dataMovimento"], errors="raise", format="mixed")
    result["valorMovimento"] = pd.to_numeric(result["valorMovimento"], errors="raise")
    if result[list(required)].isna().any().any():
        raise ValueError("Movimentos com data, valor ou tipo ausente")
    return result


def select_movement(frame: pd.DataFrame, movement_type: str | int | None) -> pd.DataFrame:
    """Require an explicitly selected accounting stage; never add unlike stages."""
    if movement_type is None or movement_type not in set(frame["tipoMovimento"].dropna()):
        raise ValueError("Escolha TIPO_MOVIMENTO a partir dos tipos observados; não somar estágios")
    return frame.loc[frame["tipoMovimento"] == movement_type].copy()
