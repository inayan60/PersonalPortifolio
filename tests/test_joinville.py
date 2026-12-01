"""Offline fixtures are deliberately synthetic, not observations of public spending."""
import contextlib
import io
import json
from pathlib import Path
import unittest
from typing import Any
from unittest.mock import Mock, patch

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import requests
import plotly.basedatatypes

from joinville import collect, normalize_movements, parse_records, select_movement

ROOT = Path(__file__).resolve().parents[1]


def fixture():
    """Two parents, repeated classification, multiple stages and missing dimension."""
    parents = []
    for unit, function in [(1, "Educação"), (2, "Saúde")]:
        parents.append({
            "codigo_unidade": unit, "exercicio": 2025,
            "endpoint_origem": "despesaOrcamentaria",
            "classificacaoCompleta.classificacaoCompleta": "teste-repetido",
            "despesa.funcao.denominacao": function,
            "despesa.subfuncao.denominacao": "Subfunção de teste",
            "despesa.programa.denominacao": None,
            "despesa.acao.denominacao": "Ação de teste",
            "naturezaDespesa.categoriaEconomica.denominacao": "Categoria de teste",
            "naturezaDespesa.grupo.denominacao": "Pessoal e Encargos Sociais",
            "naturezaDespesa.elemento.denominacao": "Elemento de teste",
            "unidadeOrcamentaria.denominacao": f"Unidade teste {unit}",
            "unidadeOrcamentaria.unidadeOrcamentariaPai.denominacao": None,
            "fonteRecurso.denominacao": "Fonte de teste",
            "listMovimentos": [
                {"dataMovimento": "2025-01-02", "valorMovimento": "10.5", "tipoMovimento": "Teste A"},
                {"dataMovimento": "2025-02-03", "valorMovimento": "2.5", "tipoMovimento": "Teste A"},
                {"dataMovimento": "2025-02-03", "valorMovimento": "99", "tipoMovimento": "Teste B"},
            ],
        })
    return pd.DataFrame(parents)


class CollectionTests(unittest.TestCase):
    def test_network_requires_consent(self):
        client = Mock()
        with self.assertRaises(RuntimeError):
            collect("despesa", [2025], [1], session=client)
        client.get.assert_not_called()

    def test_budget_and_overlap_fail_before_network(self):
        for years, units, budget in [([2024, 2025], [1, 2], 2), ([2025], [0, 1], 2), ([2025], [1, 1], 2)]:
            with self.assertRaises(ValueError):
                collect("despesa", years, units, allow_network=True, max_requests=budget)

    def test_contract_rejects_error_and_pagination(self):
        for body in [{"error": "test"}, [], {"registros": [{}]}, {"registros": [], "total": 2}, {"registros": [], "has_more": True}]:
            with self.assertRaises(ValueError):
                parse_records(body)
        self.assertEqual(parse_records({"registros": []}), [])

    @patch("joinville.time.sleep")
    def test_collection_parameters_and_origin(self, sleep):
        client = Mock()
        client.get.return_value.json.return_value = {"registros": [{"registro": {"x": 1}}]}
        result = collect("despesa", [2024, 2025], [1], allow_network=True, session=client)
        self.assertEqual(client.get.call_count, 2)
        self.assertEqual(client.get.call_args.kwargs["params"]["periodo_final"], "08/2025")
        self.assertEqual(client.get.call_args.kwargs["timeout"], (5, 30))
        self.assertEqual(result["endpoint_origem"].unique().tolist(), ["despesa"])
        self.assertEqual(result["exercicio"].tolist(), [2024, 2025])

    def test_http_error_propagates(self):
        client = Mock()
        client.get.return_value.raise_for_status.side_effect = requests.HTTPError("test")
        with self.assertRaises(requests.HTTPError):
            collect("despesa", [2025], [1], allow_network=True, session=client)

    @patch("joinville.time.sleep")
    def test_empty_response_is_explicit(self, sleep):
        client = Mock()
        client.get.return_value.json.return_value = {"registros": []}
        with self.assertRaises(ValueError):
            collect("despesa", [2025], [1], allow_network=True, session=client)


class MovementTests(unittest.TestCase):
    def test_all_movements_keep_parent_dimensions(self):
        source = fixture()
        result = normalize_movements(source)
        self.assertEqual(len(result), 6)
        self.assertEqual(result.groupby("codigo_unidade").size().tolist(), [3, 3])
        self.assertEqual(len(source.iloc[0]["listMovimentos"]), 3)
        selected = select_movement(result, "Teste A")
        self.assertEqual(len(selected), 4)
        self.assertEqual(selected["valorMovimento"].sum(), 26)
        self.assertTrue(selected.loc[selected.codigo_unidade == 2, "despesa.funcao.denominacao"].eq("Saúde").all())

    def test_invalid_amount_does_not_silently_disappear(self):
        data = fixture()
        data.iloc[0]["listMovimentos"][0]["valorMovimento"] = "invalid"
        with self.assertRaises(ValueError):
            normalize_movements(data)

    def test_stage_must_be_explicit(self):
        with self.assertRaises(ValueError):
            select_movement(normalize_movements(fixture()), None)
        data = normalize_movements(fixture())
        data["tipoMovimento"] = 0
        self.assertEqual(len(select_movement(data, 0)), len(data))

    def test_invalid_movement_contract(self):
        for value in [None, {}, [None]]:
            with self.assertRaises(ValueError):
                normalize_movements(pd.DataFrame({"listMovimentos": [value]}))


class NotebookSmokeTests(unittest.TestCase):
    def test_every_code_cell_on_small_offline_fixture(self):
        # Execute actual cell code against six synthetic movements, never a live API.
        for path in sorted(ROOT.glob("*.ipynb")):
            namespace: dict[str, Any] = {"display": lambda *args, **kwargs: None}
            with self.subTest(notebook=path.name), patch("requests.sessions.Session.request", side_effect=AssertionError("Network forbidden")), patch("joinville.collect", side_effect=lambda *a, **kw: fixture()), patch.object(plt, "show", side_effect=lambda: plt.close("all")), patch.object(plotly.basedatatypes.BaseFigure, "show"), contextlib.redirect_stdout(io.StringIO()):
                for index, cell in enumerate(json.loads(path.read_text(encoding="utf8"))["cells"]):
                    if cell["cell_type"] == "code":
                        try:
                            exec(compile("".join(cell["source"]), f"{path.name}:cell{index}", "exec"), namespace)
                            namespace["TIPO_MOVIMENTO"] = "Teste A"
                        except Exception as exc:
                            raise AssertionError(f"{path.name}:cell{index}: {exc}") from exc
                output = namespace.get("df_redux", namespace.get("df_processada"))
                assert isinstance(output, pd.DataFrame)
                self.assertEqual(len(output), 4)
                value = "valor_movimento" if "valor_movimento" in output else "valorMovimento"
                self.assertEqual(output[value].sum(), 26)


if __name__ == "__main__":
    unittest.main()
