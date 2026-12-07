# Che Viru

PWA de control de gastos personales. Funciona sin internet, sin backend y sin crear una cuenta: todo se guarda en el navegador.

**Che Viru** significa “mi dinero” en guaraní.

Demo: <https://arielbri0723-design.github.io/mi-dinero/>

## Qué hace

- Registra ingresos, retiros de efectivo, gastos, pagos de tarjeta y ajustes de saldo.
- Separa **cuenta / banco**, **efectivo en mano** y **deuda de tarjeta**.
- Permite cargar **saldos iniciales** sin contarlos como ingreso.
- Calcula semana actual, mes actual y mes anterior, con gráficos y categorías.
- Presupuesto semanal de efectivo, metas de ahorro, respaldo JSON, exportación CSV y bloqueo de pantalla.
- Metas con abono, retiro, edición y un solo abono automático por mes.
- Categorías normalizadas para que "comida", "Comida" y " comida " sumen juntas.
- Se puede instalar como app y abrir offline.

## Cómo se usa

1. Abre la demo o publica la carpeta en cualquier hosting estático (GitHub Pages, Netlify, Cloudflare Pages).
2. En el primer uso, carga tus **saldos iniciales** (cuenta y efectivo).
3. Registra tus movimientos. Para un gasto con tarjeta usa **Gasto → Tarjeta de crédito**; la deuda sube y la cuenta no baja.
4. Cuando pagues la tarjeta, registra **Pago de tarjeta** desde la cuenta o el efectivo.
5. Haz un **Respaldo JSON** seguido. Es la única copia si se borran los datos del navegador.

En el celular, los botones de respaldo, marca y borrado se agrupan en **Ajustes** para no ocupar media pantalla.

## Modelo de saldos

| Movimiento | Cuenta | Efectivo | Deuda tarjeta |
|---|---:|---:|---:|
| Ingreso en cuenta | + | | |
| Ingreso en efectivo | | + | |
| Gasto con cuenta | − | | |
| Gasto en efectivo | | − | |
| Gasto con crédito | | | + |
| Retiro | − | + | |
| Pago de tarjeta desde cuenta | − | | − |
| Pago de tarjeta en efectivo | | − | − |
| Ajuste (destino cuenta) | ± | | |
| Ajuste (destino efectivo) | | ± | |

Un ajuste solo toca el bolsillo elegido. Puede ser negativo (por ejemplo, para corregir un saldo).

## Privacidad y límites

- No hay servidor, analytics ni pedidos a terceros. Los datos no salen del dispositivo.
- Los datos viven en `localStorage`. Si limpias los datos del navegador, se pierden.
- El **bloqueo de pantalla no cifra** los datos: evita miradas casuales, pero alguien con acceso a las herramientas del navegador puede leerlos. No lo uses como única protección para información sensible.
- Un solo dispositivo. No hay sincronización entre teléfono y computadora.
- GitHub Pages comparte origen entre todos los proyectos de una misma cuenta. Para datos financieros conviene un dominio propio o un hosting separado.

## Respaldos

- **Respaldo JSON** incluye movimientos, saldos iniciales, presupuesto, metas y marca. No incluye la clave de bloqueo.
- **Restaurar → Reemplazar** reemplaza movimientos y ajustes del respaldo. La clave del respaldo se ignora para no dejarte bloqueado con una contraseña desconocida.
- **Restaurar → Fusionar** agrega solo movimientos nuevos y **no cambia** tus ajustes, tu marca ni tu clave.
- Los movimientos inválidos se descartan. Los textos y la moneda se normalizan antes de mostrarse.

## Desarrollo

No hay build ni dependencias:

```
index.html      toda la app (HTML, CSS y JS)
sw.js           service worker (offline y actualizaciones)
manifest.json   manifiesto PWA
icon-*.png      íconos
tests/          prueba de humo con Playwright
```

Al publicar cambios, sube la versión de `CACHE` en `sw.js` (`mi-dinero-v5`, `v6`, …). El HTML se pide primero a la red, así que las actualizaciones llegan al recargar; el service worker avisa cuando hay una versión nueva. Los usuarios que todavía tengan una versión anterior instalada recibirán la nueva en la próxima verificación del navegador; desde `v2`, cada apertura revisa `sw.js` y el HTML nuevo se sirve sin caché.

### Prueba de humo

Requiere Python 3 y Playwright con Chrome:

```bash
pip install playwright
python -m playwright install chrome
python tests/smoke.py
```

La prueba levanta un servidor local, carga la app en un navegador aislado y verifica saldos, ajustes negativos, tarjeta, metas (editar, abonar, retirar y + Mes), categorías normalizadas, restauración de un respaldo manipulado, fusión sin pisar la clave, menú móvil y actualización del service worker. En GitHub Actions corre con el Chromium de Playwright; en local usa Chrome por defecto. Si no tienes Chrome, ejecuta `PW_CHANNEL= python tests/smoke.py` después de `python -m playwright install chromium`.

## Pendientes conocidos

- Varias cuentas/billeteras y transferencias entre ellas.
- Cifrado real de datos y auto-bloqueo.
- Movimientos recurrentes, presupuesto por categoría e importación CSV del banco.
- Sincronización multidispositivo.
- Edición masiva e importación CSV.
