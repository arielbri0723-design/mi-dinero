#!/usr/bin/env python3
"""Prueba de humo de Mis Finanzas.

Levanta un servidor local, abre la app en Chrome con Playwright y verifica:
- saldos iniciales, cuenta, efectivo, tarjeta y ajustes negativos;
- metas (editar, abonar, retirar y + Mes), categorías y menú móvil;
- que un respaldo manipulado no ejecute HTML/JS;
- que fusionar un respaldo no pise la clave ni la marca;
- que el service worker entregue una versión nueva al recargar.

Uso:
    python tests/smoke.py
"""

from __future__ import annotations

import http.server
import json
import os
import shutil
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
ARCHIVOS = [
    "index.html",
    "sw.js",
    "manifest.json",
    "icon-192.png",
    "icon-512.png",
    "icon-512-maskable.png",
]


def assert_eq(actual, expected, mensaje):
    if actual != expected:
        raise AssertionError(f"{mensaje}\n  esperado: {expected!r}\n  obtenido: {actual!r}")


def texto(page, selector):
    return page.locator(selector).inner_text().strip()


def agregar(page, tipo, monto, metodo=None, destino=None, categoria="Prueba"):
    page.select_option("#tipo", tipo)
    page.fill("#monto", str(monto))
    if metodo is not None:
        page.select_option("#metodo", metodo)
    if destino is not None:
        page.select_option("#destino", destino)
    page.fill("#categoria", categoria)
    page.click("#btnSave")
    page.wait_for_timeout(120)


def saldos_iniciales(page, cuenta, efectivo):
    page.fill("#initialCuenta", str(cuenta))
    page.fill("#initialEfectivo", str(efectivo))
    page.click("#initialForm button[type=submit]")
    page.wait_for_timeout(120)


def escribir_json(ruta: Path, data):
    ruta.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    tmp = Path(tempfile.mkdtemp(prefix="mis-finanzas-test-"))
    for nombre in ARCHIVOS:
        shutil.copy2(ROOT / nombre, tmp / nombre)

    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(tmp), **kwargs)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    hilo = threading.Thread(target=server.serve_forever, daemon=True)
    hilo.start()
    url = f"http://127.0.0.1:{server.server_address[1]}/"

    try:
        with sync_playwright() as p:
            canal = os.environ.get("PW_CHANNEL", "chrome") or None
            browser = p.chromium.launch(channel=canal, headless=True)

            # ---------- 1. Números ----------
            ctx = browser.new_context(viewport={"width": 1280, "height": 900})
            page = ctx.new_page()
            dialogos = {"aceptar": True}

            def on_dialog(d):
                if dialogos["aceptar"]:
                    d.accept()
                else:
                    d.dismiss()

            page.on("dialog", on_dialog)
            page.goto(url, wait_until="networkidle")
            page.evaluate("localStorage.clear()")
            page.reload(wait_until="networkidle")

            assert page.locator("#onboarding").is_visible(), "La bienvenida aparece en la primera visita"
            page.click("#btnOnboardingClose")
            page.wait_for_timeout(120)
            assert not page.locator("#onboarding").is_visible(), "La bienvenida se puede ocultar"
            page.reload(wait_until="networkidle")
            assert not page.locator("#onboarding").is_visible(), "La bienvenida no vuelve a aparecer"

            assert_eq(texto(page, "#kpiSaldo"), "₲0", "Saldo inicial en cero")
            assert_eq(texto(page, "#kpiEfectivo"), "₲0", "Efectivo inicial en cero")
            assert_eq(texto(page, "#kpiDeuda"), "₲0", "Deuda inicial en cero")

            saldos_iniciales(page, 1000, 200)
            assert_eq(texto(page, "#kpiSaldo"), "₲1.000", "Saldo inicial de cuenta")
            assert_eq(texto(page, "#kpiEfectivo"), "₲200", "Saldo inicial de efectivo")

            agregar(page, "ingreso", 500, "cuenta", categoria="Sueldo")
            assert_eq(texto(page, "#kpiSaldo"), "₲1.500", "Ingreso suma a la cuenta")

            agregar(page, "gasto", 100, "efectivo", categoria="Comida")
            assert_eq(texto(page, "#kpiEfectivo"), "₲100", "Gasto en efectivo resta efectivo")

            agregar(page, "retiro", 200, categoria="Retiro")
            assert_eq(texto(page, "#kpiSaldo"), "₲1.300", "Retiro resta de la cuenta")
            assert_eq(texto(page, "#kpiEfectivo"), "₲300", "Retiro suma al efectivo")

            agregar(page, "gasto", 300, "credito", categoria="Compra crédito")
            assert_eq(texto(page, "#kpiSaldo"), "₲1.300", "Compra con crédito no toca la cuenta")
            assert_eq(texto(page, "#kpiDeuda"), "₲300", "Compra con crédito genera deuda")

            agregar(page, "ajuste", 50, destino="cuenta", categoria="Ajuste")
            assert_eq(texto(page, "#kpiSaldo"), "₲1.350", "Ajuste positivo suma a la cuenta")
            assert_eq(texto(page, "#kpiEfectivo"), "₲300", "Ajuste de cuenta no toca el efectivo")

            agregar(page, "ajuste", -30, destino="efectivo", categoria="Ajuste")
            assert_eq(texto(page, "#kpiEfectivo"), "₲270", "Ajuste negativo resta del efectivo")
            assert_eq(texto(page, "#kpiSaldo"), "₲1.350", "Ajuste de efectivo no toca la cuenta")

            agregar(page, "pago_tarjeta", 100, "cuenta", categoria="Pago tarjeta")
            assert_eq(texto(page, "#kpiSaldo"), "₲1.250", "Pago de tarjeta resta de la cuenta")
            assert_eq(texto(page, "#kpiDeuda"), "₲200", "Pago de tarjeta baja la deuda")

            assert_eq(texto(page, "#kpiIngMes"), "₲500", "Ingresos del mes")
            assert_eq(texto(page, "#kpiGasMes"), "₲400", "Gastos del mes")
            assert_eq(texto(page, "#kpiBalMes"), "₲120", "Balance del mes con ajustes")
            assert_eq(page.locator("#tbody tr").count(), 7, "Cantidad de movimientos")

            filas_ajuste = page.locator("#tbody tr", has_text="Ajuste").all_inner_texts()
            if not any("−₲30" in fila for fila in filas_ajuste):
                raise AssertionError(f"No se muestra el ajuste negativo: {filas_ajuste!r}")

            # Editar conserva el destino del ajuste y permite cambiar el signo.
            page.locator("#tbody tr", has_text="−₲30").first.locator("button[data-edit]").click()
            assert_eq(page.input_value("#destino"), "efectivo", "Editar recupera el destino del ajuste")
            assert_eq(page.input_value("#monto"), "-30", "Editar recupera el monto negativo")
            page.fill("#monto", "-40")
            page.click("#btnSave")
            assert_eq(texto(page, "#kpiEfectivo"), "₲260", "Editar un ajuste recalcula el efectivo")
            page.locator("#tbody tr", has_text="−₲40").first.locator("button[data-edit]").click()
            page.fill("#monto", "-30")
            page.click("#btnSave")
            assert_eq(texto(page, "#kpiEfectivo"), "₲270", "El ajuste vuelve a su valor original")

            # ---------- 1b. Metas y categorías ----------
            page.fill("#goalName", "Fondo de emergencia")
            page.fill("#goalTarget", "1200")
            page.fill("#goalMonthly", "100")
            page.click("#goalSubmit")
            page.wait_for_timeout(120)
            assert_eq(page.locator(".goal").count(), 1, "Meta creada")

            page.click("[data-goal-edit]")
            assert_eq(page.input_value("#goalName"), "Fondo de emergencia", "Editar carga el nombre de la meta")
            page.fill("#goalName", "Fondo de emergencia 2")
            page.fill("#goalTarget", "1500")
            page.click("#goalSubmit")
            page.wait_for_timeout(120)
            assert_eq(page.locator(".goal").count(), 1, "Editar no duplica la meta")
            assert "Fondo de emergencia 2" in texto(page, "#goalsList"), "Editar guarda el nombre nuevo"

            page.fill("[data-goal-amount]", "100")
            page.click("[data-goal-add]")
            page.wait_for_timeout(120)
            assert "₲100" in texto(page, ".goal .amt"), "Abonar suma a la meta"

            page.fill("[data-goal-amount]", "500")
            page.click("[data-goal-withdraw]")
            page.wait_for_timeout(120)
            assert "₲100" in texto(page, ".goal .amt"), "No se puede retirar más de lo ahorrado"

            page.fill("[data-goal-amount]", "40")
            page.click("[data-goal-withdraw]")
            page.wait_for_timeout(120)
            assert "₲60" in texto(page, ".goal .amt"), "Retirar resta de la meta"

            page.click("[data-goal-mes]")
            page.wait_for_timeout(150)
            assert "₲180" in texto(page, ".goal .amt"), "+ Mes abona el balance del mes"
            assert page.locator("[data-goal-mes]").is_disabled(), "+ Mes se bloquea tras abonar el mes"
            assert "Ya abonaste este mes" in texto(page, ".goal"), "La meta avisa que ya se abonó este mes"

            # La categoría se normaliza al guardar.
            agregar(page, "gasto", 5, "cuenta", categoria="  super ")
            guardado = json.loads(page.evaluate("localStorage.getItem('finanzas_movimientos_v1')"))
            assert_eq(guardado[-1]["categoria"], "Supermercado", "La categoría se normaliza")
            page.locator("#tbody tr", has_text="Supermercado").first.locator("button[data-del]").click()
            page.wait_for_timeout(150)
            assert_eq(page.locator("#tbody tr").count(), 7, "El gasto de prueba se elimina")

            page.reload(wait_until="networkidle")
            assert_eq(texto(page, "#kpiSaldo"), "₲1.250", "Los saldos persisten al recargar")
            assert_eq(page.locator("#tbody tr").count(), 7, "Los movimientos persisten")

            # ---------- 2. Respaldo manipulado ----------
            mal = {
                "app": "finanzas",
                "version": 1,
                "ajustes": {
                    "marca": {
                        "nombre": "Test",
                        "lema": "test",
                        "logo": "T",
                        "color": "#2ecc8f",
                        "acento": "#4d8dff",
                        "moneda": "<img src=x onerror=\"document.title='moneda-xss'\">",
                        "decimales": 0,
                        "miles": ".",
                    }
                },
                "movimientos": [
                    {
                        "id": "a\" onmouseover=\"document.title='id-xss'",
                        "fecha": "2026-12-01",
                        "tipo": "gasto",
                        "monto": 10,
                        "metodo": "cuenta",
                        "categoria": "<img src=x onerror=\"document.title='cat-xss'\">",
                        "detalle": "<svg onload=\"document.title='det-xss'\">",
                    }
                ],
            }
            ruta_mal = tmp / "mal.json"
            escribir_json(ruta_mal, mal)
            dialogos["aceptar"] = True
            page.set_input_files("#fileRestore", str(ruta_mal))
            page.wait_for_timeout(500)

            assert_eq(page.title(), "Test · test", "La marca válida del respaldo se respeta")
            if "moneda-xss" in page.title():
                raise AssertionError("La moneda del respaldo ejecutó script")
            if "<img" in page.locator("#periods").inner_html():
                raise AssertionError("El HTML del respaldo se inyectó en los períodos")
            tabla_html = page.locator("#tbody").inner_html()
            if "onmouseover" in tabla_html or "<img" in tabla_html or "<svg" in tabla_html:
                raise AssertionError("El HTML del respaldo se inyectó en la tabla")
            settings = json.loads(page.evaluate("localStorage.getItem('finanzas_ajustes_v1')"))
            assert_eq(settings["marca"]["moneda"], "₲", "La moneda inválida se reemplaza por la default")

            # ---------- 3. Ajuste negativo sobrevive la restauración ----------
            negativo = {
                "app": "finanzas",
                "version": 1,
                "ajustes": {"saldoInicialCuenta": 100, "saldoInicialEfectivo": 50},
                "movimientos": [
                    {
                        "id": "aj1",
                        "fecha": "2026-12-01",
                        "tipo": "ajuste",
                        "monto": -30,
                        "metodo": "cuenta",
                        "destino": "efectivo",
                        "categoria": "",
                        "detalle": "ajuste negativo",
                    }
                ],
            }
            ruta_neg = tmp / "negativo.json"
            escribir_json(ruta_neg, negativo)
            dialogos["aceptar"] = True
            page.set_input_files("#fileRestore", str(ruta_neg))
            page.wait_for_timeout(500)
            assert_eq(texto(page, "#kpiSaldo"), "₲100", "Saldo inicial restaurado")
            assert_eq(texto(page, "#kpiEfectivo"), "₲20", "Ajuste negativo restaurado")

            # ---------- 4. Fusionar no pisa clave ni marca ----------
            page.click("#btnLock")
            page.fill("#lockPass", "secreta1")
            page.fill("#lockPass2", "secreta1")
            page.click("#btnLockSave")
            page.wait_for_timeout(150)
            clave_antes = page.evaluate("JSON.parse(localStorage.getItem('finanzas_ajustes_v1')).clave")
            filas_antes = page.locator("#tbody tr").count()
            marca_antes = texto(page, "#appName")

            fusion = {
                "app": "finanzas",
                "version": 1,
                "ajustes": {
                    "marca": {"nombre": "Hack", "lema": "hack", "logo": "H", "moneda": "$"},
                    "clave": {"sal": "x", "hash": "y"},
                },
                "movimientos": [
                    {
                        "id": "merge1",
                        "fecha": "2026-12-02",
                        "tipo": "ingreso",
                        "monto": 77,
                        "metodo": "cuenta",
                        "categoria": "Fusión",
                        "detalle": "nuevo",
                    }
                ],
            }
            ruta_fusion = tmp / "fusion.json"
            escribir_json(ruta_fusion, fusion)
            dialogos["aceptar"] = False  # Cancelar = fusionar
            page.set_input_files("#fileRestore", str(ruta_fusion))
            page.wait_for_timeout(500)
            dialogos["aceptar"] = True

            assert_eq(page.locator("#tbody tr").count(), filas_antes + 1, "La fusión agrega el movimiento nuevo")
            clave_despues = page.evaluate("JSON.parse(localStorage.getItem('finanzas_ajustes_v1')).clave")
            assert_eq(clave_despues, clave_antes, "La fusión no cambia la clave")
            assert_eq(texto(page, "#appName"), marca_antes, "La fusión no cambia la marca")

            # ---------- 5. Actualización del service worker ----------
            ctx2 = browser.new_context(viewport={"width": 390, "height": 844})
            page2 = ctx2.new_page()
            page2.goto(url, wait_until="networkidle")

            assert not page2.locator("#headerActions").is_visible(), "En móvil los ajustes arrancan cerrados"
            page2.click("#btnMenu")
            assert page2.locator("#headerActions").is_visible(), "El botón Ajustes abre el menú"
            assert_eq(page2.get_attribute("#btnMenu", "aria-expanded"), "true", "El menú anuncia que está abierto")
            page2.click("#btnLock")
            page2.wait_for_timeout(120)
            assert not page2.locator("#headerActions").is_visible(), "El menú se cierra al elegir una opción"
            assert page2.locator("#lockPanel").is_visible(), "La opción elegida se abre"

            page2.evaluate("navigator.serviceWorker.ready.then(() => true)")
            page2.reload(wait_until="networkidle")
            page2.wait_for_function("navigator.serviceWorker.controller !== null", timeout=10000)

            html = (tmp / "index.html").read_text(encoding="utf-8")
            (tmp / "index.html").write_text(
                html.replace(
                    "<body>",
                    '<body><div id="version-test" hidden>VERSION NUEVA</div>',
                    1,
                ),
                encoding="utf-8",
            )
            page2.reload(wait_until="networkidle")
            assert_eq(texto(page2, "#version-test"), "VERSION NUEVA", "El HTML nuevo llega al recargar")

            ctx2.set_offline(True)
            page2.reload(wait_until="domcontentloaded")
            page2.wait_for_timeout(500)
            assert_eq(texto(page2, "#version-test"), "VERSION NUEVA", "El HTML nuevo queda disponible offline")
            agregar(page2, "gasto", 10, "cuenta", categoria="Offline")
            assert_eq(texto(page2, "#kpiSaldo"), "-₲10", "La app permite registrar movimientos offline")
            ctx2.set_offline(False)

            # La tabla no debe empujar la página en anchos intermedios.
            page.set_viewport_size({"width": 1000, "height": 800})
            page.wait_for_timeout(200)
            overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
            assert_eq(overflow, 0, "Sin overflow horizontal en tablet")

            browser.close()

        print("OK: saldos, metas, categorías, menú móvil, respaldos, XSS, fusión y service worker.")
    finally:
        server.shutdown()
        server.server_close()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
