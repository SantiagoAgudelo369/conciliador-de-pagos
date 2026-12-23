#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cruza lo que cobraste con lo que entró al banco y dice qué falta. Solo librería estándar.

    conciliar.py ejemplo/cobros.csv ejemplo/banco.csv --salida resultado.csv

cobros.csv: id, cliente, valor[, vence]          banco.csv: fecha, valor, descripcion[, id]
Acepta 1.250.000, 1,250,000.00, $ 480.000 y 480000,50. El dinero se maneja en centavos enteros.

Orden de las reglas, de la más segura a la más floja. Cada pago y cada cobro se usa una sola vez.
  1. referencia   el número del cobro aparece en la descripción y el valor es exacto
  2. nombre       mismo cliente y mismo valor
  3. partido      dos o tres pagos del mismo cliente suman un cobro
  4. agrupado     un pago cubre dos o tres cobros del mismo cliente
  5. abono        pagó de menos: se dice cuánto falta
Lo que solo coincide en el valor nunca se cruza solo: sale como 'revisar', con el candidato, para que decida una persona.
"""
import argparse
import csv
import itertools
import re
import sys
import unicodedata
from dataclasses import dataclass, field

VACIAS = {"de", "del", "la", "las", "los", "el", "y", "sas", "s", "a", "ltda", "cia", "transferencia", "pago", "abono", "consignacion",
          "nequi", "daviplata", "pse", "bre", "b", "ref", "factura"}


def plano(t):
    t = unicodedata.normalize("NFD", str(t).lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def palabras(t):
    return {p for p in re.findall(r"[a-z]+", plano(t)) if p not in VACIAS and len(p) > 1}


def centavos(t):
    """'1.250.000' -> 125000000. Entiende el punto y la coma en cualquiera de los dos papeles."""
    s = re.sub(r"[^\d.,-]", "", str(t))
    signo, s = (-1 if s.startswith("-") else 1), s.lstrip("-")
    if not re.search(r"\d", s) or "-" in s:
        raise ValueError(f"no parece un valor: {t!r}")
    corte = max(s.rfind("."), s.rfind(","))
    decimales = ""
    if corte >= 0:
        cola, sep = s[corte + 1:], s[corte]
        # es decimal si trae uno o dos dígitos y ese separador sale una sola vez
        if len(cola) in (1, 2) and s.count(sep) == 1:
            s, decimales = s[:corte], cola
    return signo * (int(re.sub(r"\D", "", s) or 0) * 100 + int(decimales.ljust(2, "0") or 0))


def pesos(c):
    signo, c = ("-" if c < 0 else ""), abs(c)
    return signo + "$" + f"{c // 100:,}".replace(",", ".") + (f",{c % 100:02d}" if c % 100 else "")


@dataclass
class Cobro:
    id: str
    cliente: str
    valor: int
    vence: str = ""


@dataclass
class Pago:
    id: str
    fecha: str
    valor: int
    descripcion: str


@dataclass
class Resultado:
    cruces: list = field(default_factory=list)       # (regla, [cobros], [pagos], falta)
    sin_pagar: list = field(default_factory=list)
    sin_dueno: list = field(default_factory=list)
    revisar: list = field(default_factory=list)      # (cobro, [pagos posibles])
    repetidos: list = field(default_factory=list)


def parecido(cliente, descripcion):
    """Qué parte del nombre del cliente aparece en la descripción, de 0 a 1."""
    c = palabras(cliente)
    return len(c & palabras(descripcion)) / len(c) if c else 0.0


def conciliar(cobros, pagos, corte=0.5):
    r, libres = Resultado(), []
    vistos = {}
    for p in pagos:
        if p.valor <= 0:
            continue                                  # las salidas de plata no son pagos de clientes
        k = (p.fecha, p.valor, plano(p.descripcion).strip()) if not p.id else p.id
        if k in vistos:
            r.repetidos.append(p)
            continue
        vistos[k] = p
        libres.append(p)
    faltan = list(cobros)

    def cruzar(regla, cs, ps):
        r.cruces.append((regla, cs, ps, sum(c.valor for c in cs) - sum(p.valor for p in ps)))
        for c in cs:
            faltan.remove(c)
        for p in ps:
            libres.remove(p)

    def cita(c, p):
        return re.search(r"(?<![a-z0-9])" + re.escape(plano(c.id)) + r"(?![a-z0-9])", plano(p.descripcion)) is not None

    def suyos(c):
        mejor = lambda p: max((parecido(x.cliente, p.descripcion) for x in cobros), default=0)  # noqa: E731
        return [p for p in libres if cita(c, p) or corte <= parecido(c.cliente, p.descripcion) >= mejor(p)]

    for c in list(faltan):
        p = next((p for p in libres if p.valor == c.valor and cita(c, p)), None)
        if p:
            cruzar("referencia", [c], [p])
    for c in list(faltan):
        ps = [p for p in suyos(c) if p.valor == c.valor]
        if ps:
            cruzar("nombre", [c], ps[:1])
    for c in list(faltan):
        ps = suyos(c)
        combo = next((x for n in (2, 3) for x in itertools.combinations(ps, n) if sum(p.valor for p in x) == c.valor), None)
        if combo:
            cruzar("partido", [c], list(combo))
    for p in list(libres):
        cs = [c for c in faltan if p in suyos(c)]
        combo = next((x for n in (2, 3) for x in itertools.combinations(cs, n) if sum(c.valor for c in x) == p.valor
                      and len({plano(c.cliente) for c in x}) == 1), None)
        if combo:
            cruzar("agrupado", list(combo), [p])
    for c in list(faltan):
        ps = suyos(c)
        if ps and sum(p.valor for p in ps) < c.valor and sum(plano(x.cliente) == plano(c.cliente) for x in faltan) == 1:
            cruzar("abono", [c], ps)
    for c in faltan:
        posibles = [p for p in libres if p.valor == c.valor]
        (r.revisar.append((c, posibles)) if posibles else r.sin_pagar.append(c))
    r.sin_dueno = libres
    return r


def leer(ruta):
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        muestra = f.read(4096)
        f.seek(0)
        sep = ";" if muestra.split("\n")[0].count(";") > muestra.split("\n")[0].count(",") else ","
        return [{plano(k).strip(): (v or "").strip() for k, v in x.items() if k} for x in csv.DictReader(f, delimiter=sep)]


def leer_cobros(ruta):
    return [Cobro(x["id"], x["cliente"], centavos(x["valor"]), x.get("vence", "")) for x in leer(ruta)]


def leer_banco(ruta):
    return [Pago(x.get("id", ""), x["fecha"], centavos(x["valor"]), x["descripcion"]) for x in leer(ruta)]


def filas(r):
    for regla, cs, ps, falta in r.cruces:
        for c in cs:
            nota = f"faltan {pesos(falta)}" if falta else ""
            yield [c.id, c.cliente, pesos(c.valor), "abono" if falta else "pagado", regla, " + ".join(f"{p.fecha} {pesos(p.valor)}" for p in ps), nota]
    for c, ps in r.revisar:
        yield [c.id, c.cliente, pesos(c.valor), "revisar", "", " o ".join(f"{p.fecha} {p.descripcion}" for p in ps), "el valor coincide, el nombre no"]
    for c in r.sin_pagar:
        yield [c.id, c.cliente, pesos(c.valor), "sin pagar", "", "", f"vence {c.vence}" if c.vence else ""]


def main(argv=None):
    a = argparse.ArgumentParser(description="Cruza cobros contra el extracto del banco")
    a.add_argument("cobros")
    a.add_argument("banco")
    a.add_argument("--salida", help="guarda el detalle en CSV")
    o = a.parse_args(argv)
    r = conciliar(leer_cobros(o.cobros), leer_banco(o.banco))
    F = list(filas(r))
    if o.salida:
        with open(o.salida, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["cobro", "cliente", "valor", "estado", "regla", "pagos", "nota"])
            w.writerows(F)
    for x in F:
        print(f"{x[0]:<8} {x[1][:26]:<26} {x[2]:>13}  {x[3]:<9} {x[4]:<10} {x[6]}".rstrip())
    for p in r.sin_dueno:
        if not any(p in ps for _, ps in r.revisar):
            print(f"pago sin dueño: {p.fecha} {pesos(p.valor)} {p.descripcion}")
    for p in r.repetidos:
        print(f"pago repetido en el extracto: {p.fecha} {pesos(p.valor)} {p.descripcion}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
