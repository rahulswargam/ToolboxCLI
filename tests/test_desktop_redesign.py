"""Title Case, Desktop-first pickers, tool-named actions and single-window runs."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from pathlib import Path

import pytest
from PIL import Image
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication

from test_desktop_ui import window
from toolboxdesktop import motion
from toolboxdesktop.catalog import TOOLS, action_label
from toolboxdesktop.common import title_case, desktop_dir


def tool(key):
    return next(t for t in TOOLS if t.key == key)


def images(folder, count):
    paths = []
    for i in range(count):
        path = folder / f"photo_{i}.png"
        Image.new("RGB", (40, 30), (20 * i, 120, 200)).save(path)
        paths.append(path)
    return paths


@pytest.mark.parametrize("text,expected", [
    ("Choose files  +", "Choose Files  +"),
    ("Images to PDF (JPG/PNG)", "Images to PDF (JPG/PNG)"),
    ("Target size per image (KB)", "Target Size per Image (KB)"),
    ("Your files. Your next move.", "Your Files. Your Next Move."),
    ("Auto · follow Windows", "Auto · Follow Windows"),
    ("to the Desktop", "To the Desktop"),
])
def test_title_case_keeps_acronyms_and_small_words(text, expected):
    assert title_case(text) == expected


def test_action_label_matches_file_count():
    assert action_label("compress_images", 1) == "Compress Image"
    assert action_label("compress_images", 3) == "Compress Images"
    assert action_label("images_to_pdf", 1) == "Convert Image to PDF"
    assert action_label("images_to_pdf", 2) == "Convert Images to PDF"
    assert action_label("resize_pdf") == "Compress PDF"


def test_file_pickers_start_on_the_desktop(window, monkeypatch):
    from PySide6.QtWidgets import QFileDialog
    seen = []
    monkeypatch.setattr(QFileDialog, "getOpenFileNames", staticmethod(lambda parent, caption, folder, filters: (seen.append(folder), ([], ""))[1]))
    monkeypatch.setattr(QFileDialog, "getExistingDirectory", staticmethod(lambda parent, caption, folder: (seen.append(folder), "")[1]))
    window.choose_files()
    window.choose_folder()
    assert seen == [desktop_dir(), desktop_dir()]
    assert Path(desktop_dir()).is_dir()


def test_run_button_names_the_tool_and_follows_selection(window, tmp_path):
    one = images(tmp_path, 1)
    form = window.create_tool_dialog(tool("compress_images"))
    assert form.run_button.text() == "Compress Images"
    form.reject()
    window.ingest_paths(one)
    form = window.create_tool_dialog(tool("compress_images"))
    assert form.run_button.text() == "Compress Image"
    form.set_path(form.path_spec, [str(p) for p in images(tmp_path, 3)])
    form.refresh_files()
    assert form.run_button.text() == "Compress Images"
    assert len(form.chips) == 3
    form.reject()


def test_tool_runs_in_one_window_then_closes_to_a_toast(window, tmp_path):
    motion.set_enabled(False)
    try:
        window.output_root = str(tmp_path / "out")
        window.show()
        paths = images(tmp_path, 2)
        form = window.create_tool_dialog(tool("compress_images"))
        form.set_path(form.path_spec, [str(p) for p in paths])
        form.refresh_files()
        form.show()
        form.start()
        assert form.pages.currentWidget() is form.job_page
        loop = QEventLoop()
        form.finished.connect(loop.quit)
        QTimer.singleShot(20000, loop.quit)
        loop.exec()
        assert not form.isVisible()
        assert window.toast.isVisible()
        assert window.toast.folder is not None and Path(window.toast.folder).is_dir()
        assert window.history[0][:2] == ["Compress Images", "Completed"]
    finally:
        motion.set_enabled(True)


def test_selected_files_flow_into_columns(window, tmp_path):
    form = window.create_tool_dialog(tool("compress_images"))
    form.set_path(form.path_spec, [str(p) for p in images(tmp_path, 6)])
    form.refresh_files()
    form.resize(900, 700)
    form.show()
    for _ in range(5):
        QApplication.processEvents()
    tiles = form.chips
    assert form.chip_box.columns >= 3
    assert tiles[0].y() == tiles[1].y() == tiles[2].y()
    assert tiles[0].x() < tiles[1].x() < tiles[2].x()
    assert tiles[form.chip_box.columns].y() > tiles[0].y()
    assert all(t.remove_button is not None for t in tiles)
    form.resize(620, 700)
    for _ in range(5):
        QApplication.processEvents()
    assert form.chip_box.columns < 4
    form.reject()


def test_job_sounds_are_valid_short_wavs_and_silent_in_tests(tmp_path, monkeypatch):
    import io
    import wave
    from toolboxdesktop import sound
    for cue in ("success", "error"):
        with wave.open(io.BytesIO(sound.build_wav(cue))) as clip:
            seconds = clip.getnframes() / clip.getframerate()
            assert clip.getnchannels() == 1 and clip.getsampwidth() == 2
            assert 0.5 < seconds < 3
    played = []
    monkeypatch.setitem(__import__("sys").modules, "winsound", type("W", (), {
        "PlaySound": staticmethod(lambda *a: played.append(a)), "SND_FILENAME": 1, "SND_ASYNC": 2, "SND_NODEFAULT": 4}))
    sound.prepare(tmp_path / "sounds")
    sound.play("success", force=True)
    assert played == []  # offscreen test runs never make noise


def test_sound_setting_is_saved(window):
    from toolboxdesktop import sound
    window.sound_choice.setCurrentIndex(window.sound_choice.findData(False))
    assert window.settings.value("sounds") is False and not sound.enabled()
    window.sound_choice.setCurrentIndex(window.sound_choice.findData(True))
    assert window.settings.value("sounds") is True and sound.enabled()


def test_drop_area_chooses_files_and_add_tile_appends(window, tmp_path, monkeypatch):
    from PySide6.QtCore import QMimeData, QUrl, QPointF, Qt
    from PySide6.QtGui import QDropEvent
    from PySide6.QtTest import QTest
    import toolboxdesktop.forms as forms
    first, second, third = [str(p.resolve()) for p in images(tmp_path, 3)]
    picks = [[first], [second]]
    monkeypatch.setattr(forms, "open_files", lambda parent, caption, filters: picks.pop(0))
    form = window.create_tool_dialog(tool("compress_images"))
    form.resize(900, 700)
    form.show()
    assert not hasattr(form, "pick_button")
    assert form.choose_button.text() == "Choose Images"
    QTest.mouseClick(form.empty, Qt.MouseButton.LeftButton)  # clicking the drop area opens the picker
    assert form.paths["files"] == [first]
    assert form.add_tile is not None and form.add_tile.accessibleName() == "Add More Images"
    form.add_tile.clicked.emit()  # Add More appends instead of replacing
    assert form.paths["files"] == [first, second]
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(second), QUrl.fromLocalFile(third)])
    drop = QDropEvent(QPointF(20, 20), Qt.DropAction.CopyAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    form.dropEvent(drop)  # drops add new files and skip ones already listed
    assert form.paths["files"] == [first, second, third]
    assert form.chip_box.tiles[-1] is form.add_tile
    form.reject()


def test_single_file_tools_offer_a_change_tile(window, tmp_path, monkeypatch):
    import fitz
    import toolboxdesktop.forms as forms
    pdfs = []
    for name in ("a.pdf", "b.pdf"):
        path = tmp_path / name
        with fitz.open() as doc:
            doc.new_page()
            doc.save(path)
        pdfs.append(str(path))
    monkeypatch.setattr(forms, "open_file", lambda parent, caption, filters: pdfs[1])
    window.ingest_paths([pdfs[0]])
    form = window.create_tool_dialog(tool("pdf_to_word"))
    assert form.choose_button.text() == "Choose PDF"
    assert form.add_tile.accessibleName() == "Change PDF"
    form.add_tile.clicked.emit()
    assert Path(form.paths["file"]) == Path(pdfs[1])
    form.reject()


def _wheel(widget, steps=-1):
    from PySide6.QtCore import QPoint, QPointF, Qt
    from PySide6.QtGui import QWheelEvent
    center = QPointF(widget.rect().center())
    event = QWheelEvent(center, QPointF(widget.mapToGlobal(QPoint(int(center.x()), int(center.y())))), QPoint(0, 0),
                        QPoint(0, 120 * steps), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                        Qt.ScrollPhase.NoScrollPhase, False)
    QApplication.sendEvent(widget, event)


def test_scrolling_over_settings_dropdowns_never_changes_them(window):
    window.resize(1100, 520)
    window.show()
    window.navigate("Settings")
    QApplication.processEvents()
    before = {box: box.currentIndex() for box in (window.theme_choice, window.motion_choice, window.sound_choice)}
    for box in before:
        box.setFocus()
        for steps in (-1, -3, 2):
            _wheel(box, steps)
    QApplication.processEvents()
    assert {box: box.currentIndex() for box in before} == before
    assert all(not box.itemIcon(i).isNull() for box in before for i in range(box.count()))
    # Picking from the list still works.
    window.theme_choice.setCurrentIndex(window.theme_choice.findData("dark"))
    assert window.active_theme == "dark" and window.settings.value("theme") == "dark"


def test_number_boxes_ignore_the_wheel_until_clicked(window):
    from toolboxdesktop.common import NumberBox
    box = NumberBox()
    box.setRange(1, 50)
    box.setValue(10)
    box.show()
    _wheel(box, 1)
    assert box.value() == 10
    box.setFocus()
    QApplication.processEvents()
    if box.hasFocus():  # offscreen windows may not take focus
        _wheel(box, 1)
        assert box.value() == 11


def test_tool_option_dropdowns_are_scroll_safe(window):
    from toolboxdesktop.common import SelectBox
    form = window.create_tool_dialog(tool("images_to_pdf"))
    field = form.fields["mode"]
    assert isinstance(field, SelectBox)
    index = field.currentIndex()
    _wheel(field, -2)
    assert field.currentIndex() == index
    form.reject()
