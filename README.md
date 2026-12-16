# Mi Trade Republic

Web para ver lo ganado y perdido con Trade Republic, las ventas, la cartera y una guía de la Renta.

- **Datos:** la web no guarda nada aquí. Sube tu CSV de movimientos en la pestaña *Actualizar*; se lee y se guarda solo en tu navegador.
- **Precios:** cada hora, GitHub Actions busca en Yahoo Finance el precio de los valores de `cartera.json` y lo publica en `precios.json`.
- **Valores nuevos:** añade su ISIN a `cartera.json` con el ticker de Yahoo, o con `""` para que se busque solo.

Orientativo: no es asesoramiento fiscal.
