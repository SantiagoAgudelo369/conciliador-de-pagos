# conciliador-de-pagos

Cruza lo que un negocio cobró con lo que entró al banco y dice qué falta, a quién y cuánto.

El caso fácil (mismo valor, misma referencia) lo resuelve cualquier hoja de cálculo. El tiempo se va en los otros: la persona que paga en dos transferencias, el cliente que paga dos facturas de una, el que abona, el que consigna sin nombre.

```bash
python3 conciliar.py ejemplo/cobros.csv ejemplo/banco.csv --salida resultado.csv
```

```
F-101    Ferretería La Unión SAS       $1.250.000  pagado    referencia
F-102    Marcela Ríos                    $480.000  pagado    partido
F-103    Panadería El Trigal             $900.000  pagado    agrupado
F-104    Panadería El Trigal             $350.000  pagado    agrupado
F-105    Jorge Iván Mesa               $2.000.000  abono     abono      faltan $500.000
F-106    Clínica Dental Sonría           $760.000  revisar              el valor coincide, el nombre no
F-107    Taller Los Pinos                $615.000  sin pagar            vence 2026-12-18
pago sin dueño: 2026-12-19 $88.000 TRANSFERENCIA LUIS ORTEGA
```

## Reglas, de la más segura a la más floja

1. **Referencia:** el número del cobro está en la descripción y el valor es exacto.
2. **Nombre:** mismo cliente y mismo valor, sin importar tildes ni mayúsculas.
3. **Partido:** dos o tres pagos del cliente suman el cobro.
4. **Agrupado:** un pago cubre dos o tres cobros del mismo cliente.
5. **Abono:** pagó de menos, y se dice cuánto falta.

Cuando solo coincide el valor, queda en `revisar` con el candidato al lado. Marcar pagado algo que nadie pagó cuesta más que una revisión de diez segundos.

Entiende `1.250.000`, `1,250,000.00`, `$ 480.000` y `480000,50`, separa por coma o punto y coma, y cuenta en centavos enteros. Los datos del ejemplo son inventados.

## Límites

Busca combinaciones de hasta tres pagos. Con miles de pagos del mismo cliente en el mismo archivo se pone lento.

## Pruebas

```bash
python3 -m unittest discover -s tests
```

Python 3.11 o más nuevo, sin instalar nada.

Lo escribo con Claude Code: yo defino qué tiene que pasar, lo pruebo y respondo por lo que publico. Licencia MIT.

*English: matches invoices against a bank statement, including split, grouped and partial payments. Amount-only matches are flagged for a person, never auto-closed.*
