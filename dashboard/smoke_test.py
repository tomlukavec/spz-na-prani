"""Rychlý test dashboardu — projde všechny listy a ověří, že se vykreslí.

Spuštění:
    python dashboard/smoke_test.py          # samostatně
    pytest dashboard/smoke_test.py          # jako součást testů

Test běží headless přes streamlit.testing.AppTest, takže nepotřebuje prohlížeč.
Data se berou z lokální cache (`dashboard/.cache/`), případně z BigQuery.
"""
from __future__ import annotations

import sys
import time
import warnings
from pathlib import Path

from streamlit.testing.v1 import AppTest

warnings.filterwarnings("ignore")

APP = Path(__file__).resolve().parent / "app.py"

PAGES = [
    ("views/prehled.py", "Co si Češi píšou na auta"),
    ("views/kdo_a_kde.py", "Kdo si značku pořizuje"),
    ("views/co_na_nich.py", "Co na nich stojí"),
    ("views/vyvoj.py", "Vývoj v čase"),
    ("views/regiony.py", "Regiony a úřady"),
    ("views/vozidla.py", "Vozidla"),
    ("views/laborator.py", "Laboratoř značek"),
    ("views/kuriozity.py", "Síň slávy"),
    ("views/cyklus.py", "Životní cyklus"),
    ("views/kvalita.py", "Datový model a kvalita"),
    ("views/pruzkumnik.py", "Průzkumník"),
]


def _body(at: AppTest) -> str:
    return " ".join(m.value for m in at.markdown) + " ".join(c.value for c in at.caption)


def test_all_pages_render() -> None:
    at = AppTest.from_file(str(APP), default_timeout=180)
    for path, marker in PAGES:
        at.switch_page(path)
        at.run()
        assert not at.exception, f"{path}: {[e.value for e in at.exception]}"
        assert marker in _body(at), f"{path}: nevykreslil se marker '{marker}'"


def test_filters_narrow_the_scope() -> None:
    """Filtr v postranním panelu musí zúžit výběr na všech listech."""
    at = AppTest.from_file(str(APP), default_timeout=180)
    at.run()
    full = _body(at)
    at.multiselect(key="f_oblast").select("Praha").run()
    assert not at.exception, [e.value for e in at.exception]
    assert _body(at) != full, "Filtr na oblast nezměnil obsah listu"
    assert "Praha" in _body(at)


def test_new_filters_exist() -> None:
    """Registrační místo, značka i model vozidla musí být filtrovatelné."""
    at = AppTest.from_file(str(APP), default_timeout=180)
    at.run()
    for key in ("f_registry", "f_brand", "f_model", "f_format"):
        assert at.multiselect(key=key) is not None, f"chybí filtr {key}"
    at.multiselect(key="f_brand").select("PORSCHE").run()
    assert not at.exception, [e.value for e in at.exception]
    models = at.multiselect(key="f_model")
    assert len(models.options) > 0, "po výběru značky se nenabídly žádné modely"


def test_theme_switch_present() -> None:
    """Přepínač vzhledu nabízí automatický, světlý i tmavý režim."""
    at = AppTest.from_file(str(APP), default_timeout=180)
    at.run()
    control = at.segmented_control(key="ui_theme")
    assert list(control.options) == ["Auto", "Světlý", "Tmavý"]


def main() -> int:
    fails = 0
    at = AppTest.from_file(str(APP), default_timeout=180)
    for path, marker in PAGES:
        t = time.time()
        at.switch_page(path)
        at.run()
        if at.exception:
            fails += 1
            print(f"FAIL {path}")
            for ex in at.exception:
                print("   ", ex.value)
            continue
        if marker not in _body(at):
            fails += 1
            print(f"FAIL {path}: marker '{marker}' nenalezen")
            continue
        print(f"OK   {path:24s} {time.time() - t:5.1f}s  "
              f"md={len(at.markdown):3d} caption={len(at.caption):2d}")
    print(f"\nChyb: {fails}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
