"""避免 QLabel / QComboBox 长文本被省略为「...」。"""
from __future__ import annotations

from PySide2.QtCore import Qt
from PySide2.QtGui import QFont, QFontMetrics
from PySide2.QtWidgets import QComboBox, QFormLayout, QLabel, QSizePolicy, QWidget


def _text_width(fm: QFontMetrics, text: str) -> int:
    if hasattr(fm, "horizontalAdvance"):
        return fm.horizontalAdvance(text)
    return fm.width(text)


def set_label_full_text(label: QLabel, text: str, *, wrap: bool = True) -> None:
    s = str(text).strip() if text is not None else ""
    if not s:
        s = "-"
    label.setText(s)
    label.setToolTip(s)
    if wrap:
        label.setWordWrap(True)
    sp = label.sizePolicy()
    if wrap:
        sp.setHorizontalPolicy(QSizePolicy.Expanding)
    else:
        sp.setHorizontalPolicy(QSizePolicy.Preferred)
    sp.setVerticalPolicy(QSizePolicy.Minimum)
    label.setSizePolicy(sp)


def tune_combo_full_text(combo: QComboBox) -> None:
    if combo.count() <= 0:
        return
    longest = max((len(combo.itemText(i)) for i in range(combo.count())), default=12)
    combo.setMinimumContentsLength(min(max(longest, 12), 56))
    combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
    for i in range(combo.count()):
        t = combo.itemText(i)
        combo.setItemData(i, t, Qt.ToolTipRole)


def configure_form_dialog_labels(root: QWidget, field_names: tuple[str, ...]) -> None:
    fl = root.findChild(QFormLayout, "formLayout")
    if fl is not None:
        if hasattr(QFormLayout, "AllNonFixedFieldsGrow"):
            fl.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        else:
            fl.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
    for name in field_names:
        w = getattr(root, name, None)
        if isinstance(w, QLabel):
            w.setWordWrap(True)
            sp = w.sizePolicy()
            sp.setHorizontalPolicy(QSizePolicy.Expanding)
            sp.setVerticalPolicy(QSizePolicy.Minimum)
            w.setSizePolicy(sp)


def fit_form_dialog_content(
    dlg: QWidget,
    field_names: tuple[str, ...],
    *,
    min_width: int = 480,
    max_width: int = 760,
    form_margin: int = 100,
) -> None:
    configure_form_dialog_labels(dlg, field_names)
    fields: list[QLabel] = []
    for name in field_names:
        w = getattr(dlg, name, None)
        if isinstance(w, QLabel):
            fields.append(w)
    if not fields:
        return

    fm = QFontMetrics(dlg.font())
    longest = 0
    for lbl in fields:
        for part in lbl.text().replace("\r", "").split("\n"):
            longest = max(longest, _text_width(fm, part))

    target_w = min(max(min_width, longest + form_margin), max_width)
    dlg.setMinimumWidth(target_w)
    dlg.resize(target_w, dlg.height())

    lay = dlg.layout()
    if lay is not None:
        lay.activate()

    field_w = max(240, target_w - form_margin)
    for lbl in fields:
        w = lbl.width() if lbl.width() > 40 else field_w
        h = lbl.heightForWidth(w)
        if h > 0:
            lbl.setMinimumHeight(h)

    if lay is not None:
        lay.activate()
    dlg.adjustSize()
    hint = dlg.sizeHint()
    dlg.resize(max(hint.width(), target_w), hint.height())
