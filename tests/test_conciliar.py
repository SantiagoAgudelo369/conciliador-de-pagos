import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
import conciliar as C  # noqa: E402


def cobro(i, cliente, valor):
    return C.Cobro(i, cliente, valor * 100)


def pago(i, valor, descripcion, fecha="2026-12-01"):
    return C.Pago(i, fecha, valor * 100, descripcion)


def cruces(r):
    return [(regla, [c.id for c in cs], [p.id for p in ps], falta // 100) for regla, cs, ps, falta in r.cruces]


class Valores(unittest.TestCase):
    def test_formatos(self):
        for t, v in (("1.250.000", 125000000), ("1,250,000.00", 125000000), ("$ 480.000", 48000000), ("480000,50", 48000050),
                     ("1.250.000,5", 125000050), ("-45,900.00", -4590000), ("12", 1200), ("0,99", 99), ("1.250", 125000)):
            self.assertEqual(C.centavos(t), v, t)

    def test_lo_que_no_es_valor_avisa(self):
        for t in ("", "pendiente", "12-34"):
            self.assertRaises(ValueError, C.centavos, t)

    def test_pesos(self):
        self.assertEqual([C.pesos(125000000), C.pesos(-4590050)], ["$1.250.000", "-$45.900,50"])


class Reglas(unittest.TestCase):
    def test_referencia_gana_aunque_otro_tenga_el_mismo_valor(self):
        r = C.conciliar([cobro("F-1", "Ana Ruiz", 100), cobro("F-10", "Ana Ruiz", 100)], [pago("p", 100, "pago F-10")])
        self.assertEqual(cruces(r), [("referencia", ["F-10"], ["p"], 0)])
        self.assertEqual([c.id for c in r.sin_pagar], ["F-1"])

    def test_nombre_sin_tildes_ni_mayusculas(self):
        r = C.conciliar([cobro("1", "Ferretería La Unión SAS", 90)], [pago("p", 90, "TRANSF FERRETERIA LA UNION")])
        self.assertEqual(cruces(r), [("nombre", ["1"], ["p"], 0)])

    def test_dos_transferencias_completan_un_cobro(self):
        r = C.conciliar([cobro("1", "Marcela Ríos", 480)], [pago("a", 250, "Marcela Rios"), pago("b", 230, "MARCELA RIOS")])
        self.assertEqual(cruces(r), [("partido", ["1"], ["a", "b"], 0)])

    def test_un_pago_cubre_dos_facturas(self):
        r = C.conciliar([cobro("1", "El Trigal", 900), cobro("2", "El Trigal", 350)], [pago("p", 1250, "panaderia el trigal")])
        self.assertEqual(cruces(r), [("agrupado", ["1", "2"], ["p"], 0)])

    def test_abono_dice_cuanto_falta(self):
        r = C.conciliar([cobro("1", "Jorge Mesa", 2000)], [pago("p", 1500, "JORGE MESA")])
        self.assertEqual(cruces(r), [("abono", ["1"], ["p"], 500)])

    def test_solo_el_valor_no_alcanza(self):
        r = C.conciliar([cobro("1", "Clínica Sonría", 760)], [pago("p", 760, "consignación oficina 214")])
        self.assertEqual((r.cruces, r.sin_pagar), ([], []))
        self.assertEqual([(c.id, [p.id for p in ps]) for c, ps in r.revisar], [("1", ["p"])])

    def test_nombres_parecidos_van_al_que_mas_coincide(self):
        r = C.conciliar([cobro("1", "Luis Ortega Paz", 80), cobro("2", "Luis Ortega Mejía", 80)], [pago("p", 80, "LUIS ORTEGA MEJIA")])
        self.assertEqual(cruces(r), [("nombre", ["2"], ["p"], 0)])

    def test_un_pago_no_se_usa_dos_veces(self):
        r = C.conciliar([cobro("1", "Ana Ruiz", 50), cobro("2", "Ana Ruiz", 50)], [pago("p", 50, "ana ruiz")])
        self.assertEqual((len(r.cruces), len(r.sin_pagar)), (1, 1))

    def test_repetidos_y_salidas(self):
        r = C.conciliar([], [pago("p", 50, "x"), pago("p", 50, "x"), pago("q", -10, "cuota de manejo")])
        self.assertEqual((len(r.repetidos), [p.id for p in r.sin_dueno]), (1, ["p"]))


class Consola(unittest.TestCase):
    def test_ejemplo_completo(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()) as s:
            C.main([str(RAIZ / "ejemplo/cobros.csv"), str(RAIZ / "ejemplo/banco.csv"), "--salida", d + "/r.csv"])
            f = Path(d, "r.csv").read_text(encoding="utf-8-sig").splitlines()
        estado = {x.split(",")[0]: x.split(",")[3] for x in f[1:]}
        self.assertEqual(estado, {"F-101": "pagado", "F-102": "pagado", "F-103": "pagado", "F-104": "pagado", "F-105": "abono",
                                  "F-106": "revisar", "F-107": "sin pagar", "F-108": "sin pagar"})
        self.assertIn("faltan $500.000", s.getvalue())
        self.assertIn("pago sin dueño: 2026-12-19 $88.000", s.getvalue())


if __name__ == "__main__":
    unittest.main()
