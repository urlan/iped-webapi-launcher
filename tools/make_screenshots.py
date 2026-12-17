"""Run the real application against a fake IPED setup and save screenshots.

Usage: QT_QPA_PLATFORM=offscreen [THEME=light] python tools/make_screenshots.py <output_dir>
Needs a JDK (javac) to build the fake iped-webapi.jar.
"""
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

from PySide6.QtGui import QFont, QGuiApplication  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from fake_iped import make_fake_install  # noqa: E402
from helpers import make_case  # noqa: E402

from iped_launcher.domain.models import AppConfig  # noqa: E402
from iped_launcher.services.config_store import ConfigStore  # noqa: E402
from iped_launcher.ui import case_picker, main_window  # noqa: E402
from iped_launcher.ui.theme import STYLE  # noqa: E402

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "screenshots")
opened = []


def pump(seconds: float = 0.3) -> None:
    end = time.time() + seconds
    while time.time() < end:
        QApplication.processEvents()
        time.sleep(0.02)


def wait_until(condition, timeout: float = 30) -> None:
    end = time.time() + timeout
    while time.time() < end and not condition():
        pump(0.1)
    if not condition():
        raise TimeoutError("condition not reached")


def shot(widget, name: str) -> None:
    pump(0.4)
    widget.grab().save(str(OUT / name))
    print("saved", name)


def non_modal(dialog_cls):
    def exec_(self):
        self.show()
        opened.append(self)
        return 0
    dialog_cls.exec = exec_


def build_demo(base: Path) -> dict:
    jar = make_fake_install(base / "iped")
    cases = base / "Casos"
    make_case(cases, "Celular João", "4.2.0", "9.2.0")
    make_case(cases, "Nuvem Google 01", "4.2.0", "9.2.0")
    op = cases / "Operação Alfa"
    for name in ("Notebook Dell", "Pendrive Kingston", "HD Externo 2TB"):
        make_case(op, name, "4.2.0", "9.2.0")
    old = make_case(cases, "Celular Antigo 2021", "", "8.11.1")
    old_install = make_fake_install(base / "old", "4.1.4", "8.11.1")
    shutil.copy(old_install, old / "iped" / "lib" / "iped-webapi.jar")
    return {"jar": str(jar), "cases": cases, "op": op, "old": old}


def main() -> None:
    import os
    os.environ.pop("JAVA_TOOL_OPTIONS", None)
    OUT.mkdir(parents=True, exist_ok=True)
    base = Path(tempfile.mkdtemp(prefix="iped_demo_"))
    demo = build_demo(base)
    app = QApplication(sys.argv)
    app.setFont(QFont("Noto Sans", 10))
    app.setStyleSheet(STYLE)
    non_modal(case_picker.CasePickerDialog)
    case_picker_answer = [case_picker.CHOOSE]
    main_window.ask_add_all = lambda parent, root, count: case_picker_answer[0]

    store = ConfigStore(base / "config")
    store.save(AppConfig(jar_path=demo["jar"], theme=os.environ.get("THEME", "dark")))
    window = main_window.MainWindow(store=store)
    window.resize(1500, 1000)
    window.show()
    wait_until(lambda: window.java_best is not None)

    # 1) add two single cases
    window.add_folder(str(demo["cases"] / "Celular João"))
    wait_until(lambda: len(window.config.cases) == 1)
    window.add_folder(str(demo["cases"] / "Nuvem Google 01"))
    wait_until(lambda: len(window.config.cases) == 2)
    wait_until(lambda: len(window.statuses) == 2)
    shot(window, "01_janela_principal.png")

    # 2) parent folder with several cases -> picker
    window.add_folder(str(demo["op"]))
    wait_until(lambda: opened)
    picker = opened.pop()
    picker.list.item(0).setCheckState(picker.list.item(0).checkState().__class__.Checked)
    picker.list.item(2).setCheckState(picker.list.item(2).checkState().__class__.Checked)
    shot(picker, "02_escolher_casos.png")
    window.add_case_paths(picker.selected())
    picker.close()

    # 3) old case -> version mismatch found before start
    window.add_folder(str(demo["old"]))
    wait_until(lambda: len(window.config.cases) == 5)
    wait_until(lambda: len(window.statuses) == 5)
    port = __import__("iped_launcher.services.network", fromlist=["x"]).find_free_block("0.0.0.0", 8080, 2)
    window.apply_config(window.config.with_network(auto=False, host="0.0.0.0", port=port))
    window.run.start()
    wait_until(lambda: window.diagnostics_panel.cards)
    shot(window, "03_diagnostico_versoes.png")
    window.tabs.setCurrentIndex(0)
    shot(window, "04_janela_com_erro.png")
    window.show_diagnostics()
    window.diagnostics_panel.cards[0].fix_button.click()
    pump(0.3)
    window.diagnostics_panel.copy_prompt()
    shot(window, "05_corrigido_e_prompt_copiado.png")
    (OUT / "exemplo_pergunta_para_IA.txt").write_text(QGuiApplication.clipboard().text(), encoding="utf-8")

    # 4) start for real: two servers (one per version)
    window.run.start()
    wait_until(lambda: window.status_pill.text().startswith("Servidor em execução"), 60)
    window.network_panel.profile_saved.emit("Sala de análise")
    window.tabs.setCurrentIndex(0)
    pump(0.5)
    shot(window, "06_servidores_em_execucao.png")

    # 5) runtime failure: case whose index disappears -> diagnosis
    window.run.stop()
    wait_until(lambda: not window.run.running, 20)
    shutil.rmtree(Path(window.config.cases[0].path) / "iped" / "index")
    (Path(window.config.cases[0].path) / "iped" / "index").mkdir()
    (Path(window.config.cases[0].path) / "iped" / "index" / "TOO_OLD").write_text("")
    window.run.start()
    wait_until(lambda: window.diagnostics_panel.cards, 60)
    shot(window, "07_erro_em_execucao.png")
    window.tabs.setCurrentIndex(0)
    shot(window, "08_janela_apos_erro.png")
    window.close()
    print("done", OUT)


if __name__ == "__main__":
    main()
