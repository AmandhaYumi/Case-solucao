import unittest
from datetime import date
from decimal import Decimal

from solucao.limpar_dados import canonical_process, parse_money, payment_deadline


class LimpezaTest(unittest.TestCase):
    def test_normaliza_processo_sem_mascara(self):
        self.assertEqual(canonical_process("00234562120208260053"), "0023456-21.2020.8.26.0053")

    def test_valor_brasileiro(self):
        self.assertEqual(parse_money("2.500,50"), Decimal("2500.50"))

    def test_data_limite_2_de_abril(self):
        self.assertEqual(payment_deadline(date(2025, 4, 2)), date(2026, 12, 31))
        self.assertEqual(payment_deadline(date(2025, 4, 3)), date(2027, 12, 31))


if __name__ == "__main__":
    unittest.main()
