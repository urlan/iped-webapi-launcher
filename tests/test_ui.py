"""GUI tests (pytest-qt, offscreen): main flows of the window."""
import os

import pytest
from helpers import make_case, make_jar

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QMessageBox  # noqa: E402

from iped_launcher.domain.issues import FixKind, Issue  # noqa: E402
from iped_launcher.domain.models import AppConfig  # noqa: E402
from iped_launcher.services.config_store import ConfigStore  # noqa: E402
from iped_launcher.ui import main_window as mw  # noqa: E402
from iped_launcher.ui.log_panel import HTTP, JAR  # noqa: E402


@pytest.fixture
def messages(monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: shown.append(a[1:3]))
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: shown.append(a[1:3]))
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.Yes)
    return shown


@pytest.fixture
def window(qtbot, tmp_path, messages):
    jar = make_jar(tmp_path / "iped" / "lib" / "iped-webapi.jar")
    store = ConfigStore(tmp_path / "cfg")
    store.save(AppConfig(jar_path=str(jar)))
    win = mw.MainWindow(store=store, auto_locate=False)
    qtbot.addWidget(win)
    yield win
    win.bg.wait()


def test_add_single_case_suggests_id(qtbot, window, tmp_path):
    case = make_case(tmp_path, "Celular João")
    window.add_folder(str(case))
    qtbot.waitUntil(lambda: len(window.config.cases) == 1, timeout=5000)
    assert window.config.cases[0].id == "celular-joao"
    assert window.store.load().cases == window.config.cases


def test_same_folder_twice_is_ignored(qtbot, window, tmp_path):
    case = make_case(tmp_path, "c1")
    window.add_case_paths([str(case)])
    window.add_case_paths([str(case)])
    assert len(window.config.cases) == 1


def test_parent_folder_add_all(qtbot, window, tmp_path, monkeypatch):
    for name in ("a", "b", "c"):
        make_case(tmp_path / "op", name)
    monkeypatch.setattr(mw, "ask_add_all", lambda *a: mw.ADD_ALL)
    window.add_folder(str(tmp_path / "op"))
    qtbot.waitUntil(lambda: len(window.config.cases) == 3, timeout=5000)


def test_parent_folder_choose(qtbot, window, tmp_path, monkeypatch):
    for name in ("a", "b", "c"):
        make_case(tmp_path / "op", name)
    monkeypatch.setattr(mw, "ask_add_all", lambda *a: mw.CHOOSE)

    from PySide6.QtCore import Qt

    def fake_exec(dialog):
        assert dialog.ok.isEnabled() is False
        dialog.list.item(1).setCheckState(Qt.Checked)
        assert dialog.ok.isEnabled() and dialog.ok.text() == "Adicionar 1 selecionado"
        return 1
    monkeypatch.setattr(mw.CasePickerDialog, "exec", fake_exec)
    window.add_folder(str(tmp_path / "op"))
    qtbot.waitUntil(lambda: len(window.config.cases) == 1, timeout=5000)
    assert window.config.cases[0].id == "b"


def test_folder_without_cases(qtbot, window, tmp_path, messages):
    (tmp_path / "empty").mkdir()
    window.add_folder(str(tmp_path / "empty"))
    qtbot.waitUntil(lambda: bool(messages), timeout=5000)
    assert messages[0][0] == "Nenhum caso encontrado"


def test_edit_id_validation(qtbot, window, tmp_path, monkeypatch):
    window.add_case_paths([str(make_case(tmp_path, "a")), str(make_case(tmp_path, "b"))])
    asked = []
    answer = [QMessageBox.No]
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: asked.append(a[2]) or answer[0])
    window._id_edited(1, "a")
    assert window.config.cases[1].id == "b" and "“a-2”" in asked[-1]
    answer[0] = QMessageBox.Yes
    window._id_edited(1, "Caso X")
    assert window.config.cases[1].id == "caso-x"
    window._id_edited(1, "daniel.silva_2026-03-30.11-24-58")
    assert window.config.cases[1].id == "daniel.silva_2026-03-30.11-24-58"


def test_remove_case(window, tmp_path):
    window.add_case_paths([str(make_case(tmp_path, "a"))])
    window.cases_panel.table.cellClicked.emit(0, 4)
    assert window.config.cases == []


def test_profiles(window):
    panel = window.network_panel
    panel.manual_radio.setChecked(True)
    panel.host_edit.setText("127.0.0.1")
    panel.port_spin.setText("9091")
    panel._emit()
    panel.profile_saved.emit("Sala 2")
    assert window.config.profiles[0].port == 9091
    window.apply_config(window.config.with_network(auto=True))
    panel.profile_applied.emit("Sala 2")
    assert (window.config.network.auto, window.config.network.port) == (False, 9091)
    panel.profile_deleted.emit("Sala 2")
    assert window.config.profiles == []


def test_preflight_error_opens_diagnostics(qtbot, window, monkeypatch):
    seen = []
    monkeypatch.setattr(mw.RunController, "show_issues", lambda self, t, issues, l: seen.append(issues))
    window.run.start()
    qtbot.waitUntil(lambda: bool(seen), timeout=5000)
    assert seen[0][0].code == "PRE-01"
    assert window.server_panel.start_button.isEnabled()


def test_config_fixes_from_dialog(qtbot, window, tmp_path):
    window.add_case_paths([str(make_case(tmp_path, "a"))])
    results = []
    window.fixes.apply(Issue("X", "t", "c", "s", fix=FixKind.REMOVE_CASE,
                             target=str(tmp_path / "a" / "iped" / "index")), lambda ok, m: results.append(ok))
    window.fixes.apply(Issue("X", "t", "c", "s", fix=FixKind.PER_VERSION_SERVERS), lambda ok, m: results.append(ok))
    window.fixes.apply(Issue("X", "t", "c", "s", fix=FixKind.PER_VERSION_SERVERS), lambda ok, m: results.append(ok))
    window.fixes.apply(Issue("X", "t", "c", "s"), lambda ok, m: results.append(ok))
    assert results == [True, True, False, False]
    assert window.config.cases == [] and window.config.per_version_servers


def test_change_port_fix(qtbot, window):
    results = []
    window.fixes.apply(Issue("X", "t", "c", "s", fix=FixKind.CHANGE_PORT), lambda ok, m: results.append((ok, m)))
    qtbot.waitUntil(lambda: bool(results), timeout=10000)
    assert results[0][0] and window.config.network.port > 8080 and not window.config.network.auto


def test_issues_go_to_diagnostics_tab(qtbot, window):
    issue = Issue("ERR-03", "Porta ocupada", "causa", "solução", fix=FixKind.NONE, evidence="BindException")
    window.run.show_issues("O servidor parou com erro", [issue], ["linha"])
    assert window.tabs.currentWidget() is window.log_tab
    assert window.tabs.tabText(window.tabs.indexOf(window.log_tab)) == "Log e diagnóstico (1)"
    assert len(window.diagnostics_panel.cards) == 1 and not window.banner.isHidden()
    window.diagnostics_panel.copy_prompt()
    from PySide6.QtGui import QGuiApplication
    text = QGuiApplication.clipboard().text()
    assert "ERR-03" in text and "sem rodeios" in text
    window.hide_banner()
    window.diagnostics_panel.clear()
    assert window.diagnostics_panel.cards == []
    assert window.tabs.tabText(window.tabs.indexOf(window.log_tab)) == "Log e diagnóstico"


def test_issue_card_fix(qtbot, window):
    from iped_launcher.ui.diagnostics_panel import IssueCard
    card = IssueCard(Issue("X", "t", "c", "s", fix=FixKind.CHANGE_PORT), lambda i, d: d(True, "ok"))
    qtbot.addWidget(card)
    card.fix_button.click()
    assert card.badge.text() == "Corrigido"


def test_log_filters(window):
    log = window.log_panel
    log.append("saida do jar", JAR)
    log.append("GET /search", HTTP)
    assert "GET /search" in log.text.toPlainText()
    log.checks[HTTP].setChecked(False)
    assert "GET /search" not in log.text.toPlainText() and "saida do jar" in log.text.toPlainText()
    assert log.lines() == ["saida do jar", "GET /search"]
    assert set(log.checks) == {JAR, HTTP}


def test_two_tabs_without_mcp(window):
    assert [window.tabs.tabText(i) for i in range(window.tabs.count())] == ["Servidor IPED", "Log e diagnóstico"]


def test_theme_toggle_is_saved(window):
    from PySide6.QtWidgets import QApplication
    assert window.config.theme == "dark"
    assert window.theme_button.text().endswith("Modo claro")
    window.toggle_theme()
    assert window.config.theme == "light" and window.store.load().theme == "light"
    assert "#F4F6F9" in QApplication.instance().styleSheet()
    assert window.theme_button.text().endswith("Modo escuro")
    window.toggle_theme()
    assert window.store.load().theme == "dark"


def test_log_requests_checkbox_is_saved(window):
    assert window.network_panel.log_requests_check.isChecked()
    window.network_panel.log_requests_check.setChecked(False)
    assert window.store.load().log_requests is False


def test_emblem_loads(window):
    from iped_launcher.ui.emblem import app_icon, emblem_pixmap
    assert not emblem_pixmap(44).isNull() and emblem_pixmap(16).width() == 16
    assert emblem_pixmap(44, 2.0).width() == 88
    assert not app_icon().isNull() and not window.windowIcon().isNull()


def test_running_pill_shows_and_copies_address(window, monkeypatch):
    from PySide6.QtGui import QGuiApplication
    run = window.run
    run.access_urls = ["http://10.0.0.5:8080"]
    window.set_status("running", run._running_text())
    assert window.status_pill.text() == "Servidor em execução · http://10.0.0.5:8080"
    monkeypatch.setattr(type(run), "running", property(lambda self: True))
    window.status_pill.clicked.emit()
    assert QGuiApplication.clipboard().text() == "http://10.0.0.5:8080"
    run.access_urls = ["http://10.0.0.5:8080", "http://10.0.0.5:8081"]
    assert run._running_text().endswith("(+1 servidor)")
    window.server_panel.set_urls(["http://127.0.0.1:8080"], ["http://10.0.0.5:8080"])
    assert "Na rede:" in window.server_panel.url_label.text()
