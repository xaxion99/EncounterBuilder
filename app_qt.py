"""
DnD 5e Encounter Builder (Qt)
-----------------------------
This application is a Qt-based tool for building and managing Dungeons & Dragons 5th Edition encounters.
It allows users to manage monsters, groups, and encounters, and provides features for importing/exporting data.

Modules:
- PySide6: Provides the Qt framework for the GUI.
- SQLAlchemy: Used for database interactions.
- Custom modules: dmg_math, import_csv, db_json, and models for specific functionalities.

Classes:
- MonsterTableModel: Model for displaying monsters in a table.
- MonsterEditor: Dialog for editing monster details.
- MonsterViewerDock: Widget for viewing monster details.
- EncounterTableModel: Model for displaying encounter entries.
- StatblockTabPanel: Manages statblock viewers in a tabbed interface.
- Main: Main application window managing the overall UI and interactions.

Functions:
- cr_to_float: Converts a challenge rating string to a float.
- main: Entry point for the application.
"""

import sys, json, math
from typing import Optional, List
from PySide6.QtCore import Qt, QAbstractTableModel, QModelIndex, QSettings, QByteArray, QCoreApplication, QTimer
from PySide6.QtGui import QAction, QKeySequence, QTextDocument, QClipboard
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import (
    QApplication, QWidget, QMainWindow, QFileDialog, QMessageBox,
    QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QComboBox, QTableView,
    QPushButton, QSpinBox, QSplitter, QTextEdit, QFormLayout, QDialog,
    QDialogButtonBox, QMenuBar, QDockWidget, QInputDialog,
    QScrollArea, QTabWidget, QGridLayout, QTextBrowser, QToolBar, QMenu
)
from sqlalchemy import select
from sqlalchemy.orm import Session
from models import init_db, SessionLocal, Monster, Encounter, EncounterEntry, Group, GroupMonster
from dmg_math import CR_XP, monster_multiplier, party_thresholds, THRESHOLDS, difficulty_from_xp
import import_csv as importer
from db_json import export_db, import_db


def cr_to_float(cr: str) -> Optional[float]:
    """
    Convert a challenge rating (CR) string to a float.
    Handles fractions and empty values.
    """
    if not cr:
        return None
    s = str(cr).strip()
    if not s or s in ("—", "-"):
        return None
    token = s.split()[0]
    try:
        if "/" in token:
            a, b = token.split("/")
            return float(a) / float(b)
        return float(token)
    except:
        return None


class MonsterTableModel(QAbstractTableModel):
    """
    Model for displaying a list of monsters in a table view.
    """
    HEADERS = ["ID", "Name", "CR", "Type", "Size", "Source", "Env"]

    def __init__(self, rows: List[Monster]):
        super().__init__()
        self.rows = rows

    def rowCount(self, parent=QModelIndex()) -> int:
        return len(self.rows)

    def columnCount(self, parent=QModelIndex()) -> int:
        return len(self.HEADERS)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or role not in (Qt.DisplayRole, Qt.EditRole):
            return None
        m: Monster = self.rows[index.row()]
        c = index.column()
        if c == 0: return m.id
        if c == 1: return m.name
        if c == 2: return m.cr or ""
        if c == 3: return m.type or ""
        if c == 4: return m.size or ""
        if c == 5: return m.source or ""
        if c == 6: return m.environment or ""
        return None

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role != Qt.DisplayRole:
            return None
        if orientation == Qt.Horizontal:
            return self.HEADERS[section]
        return section + 1

    def monster_at(self, row: int) -> Optional[Monster]:
        if 0 <= row < len(self.rows):
            return self.rows[row]
        return None


class MonsterEditor(QDialog):
    """
    Dialog for editing monster details.
    Provides a resizable and scrollable interface with fields and tabs for monster attributes.
    """

    def __init__(self, session: Session, monster: Optional[Monster] = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Monster Editor")
        self.session = session
        self.monster = monster
        self.setMinimumSize(900, 600)  # scalable
        self.setSizeGripEnabled(True)

        # Which fields go in the compact 2-column grid vs. long text tabs
        grid_fields = [
            ("name", "Name"), ("cr", "CR"), ("type", "Type"), ("size", "Size"),
            ("alignment", "Alignment"), ("ac", "AC"), ("hp", "HP"), ("speed", "Speed"),
            ("strength", "Strength"), ("dexterity", "Dexterity"), ("constitution", "Constitution"),
            ("intelligence", "Intelligence"), ("wisdom", "Wisdom"), ("charisma", "Charisma"),
            ("saving_throws", "Saving Throws"), ("skills", "Skills"),
            ("damage_vulnerabilities", "Damage Vulnerabilities"), ("damage_resistances", "Damage Resistances"),
            ("damage_immunities", "Damage Immunities"), ("condition_immunities", "Condition Immunities"),
            ("senses", "Senses"), ("languages", "Languages"),
            ("environment", "Environment"), ("treasure", "Treasure"),
            ("source", "Source"), ("page", "Page"),
        ]
        long_text_fields = [
            ("traits", "Traits"), ("actions", "Actions"), ("bonus_actions", "Bonus Actions"),
            ("reactions", "Reactions"), ("legendary_actions", "Legendary Actions"),
            ("mythic_actions", "Mythic Actions"), ("lair_actions", "Lair Actions"),
            ("regional_effects", "Regional Effects"),
        ]

        self.edits: dict[str, QWidget] = {}

        # ---------- Scrollable body ----------
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        body = QWidget()
        scroll.setWidget(body)
        body_layout = QVBoxLayout(body)

        # ---------- Grid (2 columns) ----------
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(8)

        def add_grid_row(r: int, key: str, label: str):
            w = QLineEdit(str(getattr(self.monster, key) or "")) if self.monster else QLineEdit()
            self.edits[key] = w
            grid.addWidget(QLabel(label), r, 0)
            grid.addWidget(w, r, 1)

        # pack fields in two columns by rows
        # we’ll do pairs per row: left(label+edit), right(label+edit)
        row = 0
        for i in range(0, len(grid_fields), 2):
            # left
            k1, l1 = grid_fields[i]
            add_grid_row(row, k1, l1)
            # right (if any)
            if i + 1 < len(grid_fields):
                k2, l2 = grid_fields[i + 1]
                w = QLineEdit(str(getattr(self.monster, k2) or "")) if self.monster else QLineEdit()
                self.edits[k2] = w
                grid.addWidget(QLabel(l2), row, 2)
                grid.addWidget(w, row, 3)
            row += 1

        body_layout.addLayout(grid)

        # ---------- Tabs for long text ----------
        tabs = QTabWidget()
        for key, label in long_text_fields:
            te = QTextEdit()
            te.setPlainText(str(getattr(self.monster, key) or "")) if self.monster else None
            self.edits[key] = te
            page = QWidget()
            v = QVBoxLayout(page)
            v.addWidget(te)
            tabs.addTab(page, label)
        body_layout.addWidget(tabs)

        # ---------- Buttons ----------
        btns = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.save)
        btns.rejected.connect(self.reject)

        if monster is not None:
            # Add a Delete button on the left
            delete_btn = QPushButton("Delete")
            delete_btn.clicked.connect(self.delete_monster)
            btns.addButton(delete_btn, QDialogButtonBox.DestructiveRole)

        # ---------- Outer layout ----------
        outer = QVBoxLayout(self)
        outer.addWidget(scroll)
        outer.addWidget(btns)

        self.resize(1000, 700)

    def save(self):
        """
        Save the monster details to the database.
        """
        payload = {}
        for k, w in self.edits.items():
            if isinstance(w, QTextEdit):
                payload[k] = w.toPlainText()
            else:
                payload[k] = w.text().strip() or None

        # cast ability scores if possible
        for abil in ["strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma"]:
            if payload.get(abil) not in (None, ""):
                try:
                    payload[abil] = int(payload[abil])
                except Exception:
                    pass

        if self.monster is None:
            m = Monster(**payload)
            self.session.add(m)
        else:
            for k, v in payload.items():
                setattr(self.monster, k, v)

        self.session.commit()
        self.accept()

    def delete_monster(self):
        """
        Delete the current monster from the database.
        """
        if not self.monster:
            return
        ret = QMessageBox.question(self, "Delete?", f"Delete '{self.monster.name}'?")
        if ret == QMessageBox.Yes:
            self.session.delete(self.monster)
            self.session.commit()
            self.accept()


class MonsterViewerDock(QWidget):
    """
    Widget for viewing monster details.
    Provides options to copy text, export to PDF, and pin the view.
    """

    def __init__(self, monster: Monster, parent=None):
        super().__init__(parent)
        self.monster = monster

        # ----- Toolbar -----
        tb = QToolBar(self)
        act_copy_txt = QAction("Copy Text", self)
        act_copy_html = QAction("Copy HTML", self)
        act_print = QAction("Print", self)
        act_pin = QAction("Pin", self)
        act_pin.setCheckable(True)
        act_print.setShortcut(QKeySequence("Ctrl+P"))

        tb.addAction(act_copy_txt)
        tb.addAction(act_copy_html)
        tb.addSeparator()
        tb.addAction(act_print)
        tb.addSeparator()
        tb.addAction(act_pin)

        # ----- Viewer -----
        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(False)
        self.view.setHtml(self.render_html(monster))
        self.view.setStyleSheet("""
            QTextBrowser {
                font-family: 'Segoe UI', 'Helvetica Neue', Arial, sans-serif;
                font-size: 11pt;
            }
            h1 { font-size: 22pt; margin-bottom: 4px; }
            .subtitle { color: #555; margin-bottom: 12px; }
            .pill { display: inline-block; background: #eee; border-radius: 8px; padding: 2px 8px; margin-right: 6px; }
            table.abilities { border-collapse: collapse; margin: 10px 0 14px 0; }
            table.abilities th, table.abilities td { border: 1px solid #ddd; padding: 6px 10px; text-align: center; }
            .section h2 { font-size: 14pt; border-bottom: 1px solid #ccc; margin-top: 16px; }
            .kv { margin: 6px 0; }
            .kv b { display: inline-block; min-width: 140px; }
            .block { white-space: pre-wrap; }
        """)

        # ----- Buttons -----
        btn_close = QPushButton("Close")
        btn_close.clicked.connect(self.close_parent_dock)

        # ----- Layout -----
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(btn_close)

        lay = QVBoxLayout(self)
        lay.addWidget(tb)
        lay.addWidget(self.view)
        lay.addLayout(row)

        # Shortcuts / actions
        act_copy_txt.triggered.connect(self.copy_text)
        act_copy_html.triggered.connect(self.copy_html)
        act_print.triggered.connect(self.export_pdf)
        act_pin.toggled.connect(self.toggle_pin)
        self.addAction(act_print)

    def close_parent_dock(self):
        dock = self.parentWidget()
        dock.close()

    def copy_text(self):
        QApplication.clipboard().setText(self.view.toPlainText(), QClipboard.Clipboard)

    def copy_html(self):
        QApplication.clipboard().setText(self.view.toHtml(), QClipboard.Clipboard)

    def toggle_pin(self, checked: bool):
        dock = self.parentWidget()
        # If docked, pin doesn't apply—flip to floating
        if checked and not dock.isFloating():
            dock.setFloating(True)

        flags = dock.windowFlags()
        if checked:
            dock.setWindowFlags(flags | Qt.WindowStaysOnTopHint)
        else:
            dock.setWindowFlags(flags & ~Qt.WindowStaysOnTopHint)
        dock.show()

    def export_pdf(self):
        """
        Export the monster details to a PDF file.
        """
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        from PySide6.QtGui import QTextDocument
        from PySide6.QtPrintSupport import QPrinter

        path, _ = QFileDialog.getSaveFileName(self, "Export Monster PDF", "", "PDF (*.pdf)")
        if not path:
            return
        doc = QTextDocument()
        doc.setHtml(self.view.toHtml())
        printer = QPrinter(QPrinter.HighResolution)
        printer.setOutputFormat(QPrinter.PdfFormat)
        printer.setOutputFileName(path)
        doc.print_(printer)
        QMessageBox.information(self, "PDF", "Monster exported to PDF.")

    def render_html(self, m: Monster) -> str:
        """
        Render the monster details as HTML for display.
        """

        def esc(x):
            return "" if x is None else (
                str(x).replace("&", "&")
                .replace("<", "<")
                .replace(">", ">")
            )

        def abil(v): return esc(v) if v not in (None, "", "—") else "—"

        subt = " · ".join(
            [p for p in [
                f"{esc(m.size)} {esc(m.type)}" if (m.size or m.type) else "",
                esc(m.alignment) if m.alignment else "",
                (f"Src: {esc(m.source)} p.{esc(m.page)}" if m.source else ""),
            ] if p]
        )

        def block(label, text):
            text = (text or "").strip()
            return f"<div class='section'><h2>{label}</h2><div class='block'>{esc(text)}</div></div>" if text else ""

        return f"""
        <h1>{esc(m.name)}</h1>
        <div class='subtitle'>{subt}</div>
        <div class='kv'><span class='pill'>CR {esc(m.cr) or "—"}</span>
            <b>AC</b> {esc(m.ac) or "—"}    
            <b>HP</b> {esc(m.hp) or "—"}    
            <b>Speed</b> {esc(m.speed) or "—"}
        </div>
        <table class="abilities">
            <tr><th>STR</th><th>DEX</th><th>CON</th><th>INT</th><th>WIS</th><th>CHA</th></tr>
            <tr>
                <td>{abil(m.strength)}</td>
                <td>{abil(m.dexterity)}</td>
                <td>{abil(m.constitution)}</td>
                <td>{abil(m.intelligence)}</td>
                <td>{abil(m.wisdom)}</td>
                <td>{abil(m.charisma)}</td>
            </tr>
        </table>
        {block("Traits", m.traits)}
        {block("Actions", m.actions)}
        {block("Bonus Actions", m.bonus_actions)}
        {block("Reactions", m.reactions)}
        {block("Legendary Actions", m.legendary_actions)}
        {block("Mythic Actions", m.mythic_actions)}
        {block("Lair Actions", m.lair_actions)}
        {block("Regional Effects", m.regional_effects)}
        """


class EncounterTableModel(QAbstractTableModel):
    """
    Model for displaying encounter entries in a table view.
    """
    HEADERS = ["Qty", "Name/Group", "CR/—", "Type", "Source", "Init", "HP", "Notes"]

    def __init__(self, session: Session, enc: Encounter):
        super().__init__()
        self.session = session
        self.enc = enc
        self.refresh()

    def refresh(self):
        """
        Refresh the model data from the database.
        """
        self.rows = []
        for e in self.enc.entries:
            if e.monster_id:
                m = self.session.get(Monster, e.monster_id)
                self.rows.append((e, e.quantity, m.name if m else "(missing)", m.cr if m else "", m.type if m else "",
                                  m.source if m else "", e.initiative, e.hp, e.notes or ""))
            elif e.group_id:
                g = self.session.get(Group, e.group_id)
                self.rows.append(
                    (e, e.quantity, f"[Group] {g.name if g else '(missing)'}", "—", "—", "", e.initiative, e.hp,
                     e.notes or ""))

    def rowCount(self, parent=QModelIndex()) -> int:
        return len(self.rows)

    def columnCount(self, parent=QModelIndex()) -> int:
        return len(self.HEADERS)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        e, qty, name, cr, typ, src, initv, hpv, notes = self.rows[index.row()]
        c = index.column()
        if role in (Qt.DisplayRole, Qt.EditRole):
            return [qty, name, cr, typ, src, initv if initv is not None else "", hpv if hpv is not None else "", notes][
                c]
        return None

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role != Qt.DisplayRole:
            return None
        if orientation == Qt.Horizontal:
            return self.HEADERS[section]
        return section + 1

    def flags(self, index):
        base = Qt.ItemIsSelectable | Qt.ItemIsEnabled
        if not index.isValid():
            return base
        if index.column() in (0, 5, 6, 7):
            return base | Qt.ItemIsEditable
        return base

    def setData(self, index, value, role=Qt.EditRole):
        if role != Qt.EditRole or not index.isValid():
            return False
        e, qty, name, cr, typ, src, initv, hpv, notes = self.rows[index.row()]
        c = index.column()
        if c == 0:
            try:
                e.quantity = max(1, int(value))
            except:
                return False
        elif c == 5:
            try:
                e.initiative = int(value)
            except:
                e.initiative = None
        elif c == 6:
            try:
                e.hp = int(value)
            except:
                e.hp = None
        elif c == 7:
            e.notes = str(value)
        else:
            return False
        self.session.commit()
        self.refresh()
        self.dataChanged.emit(index, index)
        return True

    def entry_at(self, row: int) -> Optional[EncounterEntry]:
        if 0 <= row < len(self.rows):
            return self.rows[row][0]
        return None

    def calc_stats(self):
        """
        Calculate encounter statistics such as total XP, difficulty, and thresholds.
        """
        if self.enc.party_json and isinstance(self.enc.party_json, dict) and self.enc.party_json.get("levels"):
            levels = [int(v) for v in self.enc.party_json["levels"] if str(v).strip()]
            party_size = len(levels) if levels else (self.enc.party_size or 4)
            thresholds = {"easy": 0, "medium": 0, "hard": 0, "deadly": 0}
            for lv in levels:
                lv = max(1, min(20, int(lv)))
                th = THRESHOLDS[lv]
                for k in thresholds:
                    thresholds[k] += th[k]
        else:
            party_size = self.enc.party_size or 4
            thresholds = party_thresholds(self.enc.party_level or 1, party_size)

        total_xp = 0
        total_count = 0
        for e in self.enc.entries:
            if e.monster_id:
                m = self.session.get(Monster, e.monster_id)
                if m:
                    xp = CR_XP.get((m.cr or "").split()[0], 0)
                    total_xp += xp * max(1, e.quantity)
                    total_count += max(1, e.quantity)
            elif e.group_id:
                g = self.session.get(Group, e.group_id)
                if g:
                    for gm in g.members:
                        m = self.session.get(Monster, gm.monster_id)
                        if not m:
                            continue
                        qty = max(1, gm.quantity) * max(1, e.quantity)
                        xp = CR_XP.get((m.cr or "").split()[0], 0)
                        total_xp += xp * qty
                        total_count += qty
        mult = monster_multiplier(total_count, party_size)
        adjusted = int(total_xp * mult)
        if adjusted < thresholds["easy"]:
            diff = "Trivial"
        elif adjusted < thresholds["medium"]:
            diff = "Easy"
        elif adjusted < thresholds["hard"]:
            diff = "Medium"
        elif adjusted < thresholds["deadly"]:
            diff = "Hard"
        else:
            diff = "Deadly"
        return total_xp, mult, adjusted, thresholds, diff, total_count


class StatblockTabPanel(QWidget):
    """
    A tab widget that hosts statblock viewers reliably.
    """

    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self._close_tab)
        self.tabs.setMovable(True)
        self._id_to_idx = {}  # monster_id -> tab index

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.tabs)

        # Optional: right-click menu on tab
        self.tabs.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tabs.customContextMenuRequested.connect(self._tab_ctx_menu)

    def has(self, monster_id: int) -> bool:
        return monster_id in self._id_to_idx

    def focus(self, monster_id: int):
        idx = self._id_to_idx.get(monster_id)
        if idx is not None:
            self.tabs.setCurrentIndex(idx)

    def add_viewer(self, monster, viewer_widget: QWidget):
        # If already present, focus
        if monster.id in self._id_to_idx:
            self.focus(monster.id)
            return

        idx = self.tabs.addTab(viewer_widget, monster.name or "Monster")
        self._id_to_idx[monster.id] = idx
        self.tabs.setCurrentIndex(idx)

    def remove_viewer(self, monster_id: int) -> QWidget | None:
        idx = self._id_to_idx.get(monster_id)
        if idx is None:
            return None
        w = self.tabs.widget(idx)
        self.tabs.removeTab(idx)
        # fix indices after removal
        self._id_to_idx = {mid: (i if i < idx else i - 1) for mid, i in self._id_to_idx.items() if mid != monster_id}
        return w

    def _close_tab(self, idx: int):
        # Close just removes it; viewer will be GC'ed
        for mid, i in list(self._id_to_idx.items()):
            if i == idx:
                self._id_to_idx.pop(mid, None)
                break
        w = self.tabs.widget(idx)
        self.tabs.removeTab(idx)
        w.deleteLater()

    def _tab_ctx_menu(self, pos):
        idx = self.tabs.tabBar().tabAt(pos)
        if idx < 0: return
        # Find monster_id for this tab
        monster_id = None
        for mid, i in self._id_to_idx.items():
            if i == idx:
                monster_id = mid
                break
        if monster_id is None:
            return

        m = QMenu(self)
        act_pop_out = m.addAction("Pop Out to Dock")
        act_close = m.addAction("Close")
        act = m.exec_(self.tabs.mapToGlobal(pos))
        if not act: return

        if act == act_close:
            self._close_tab(idx)
        elif act == act_pop_out:
            # Detach this tab back to an individual dock
            w = self.remove_viewer(monster_id)
            if w:
                self.main._create_dock_from_viewer(monster_id, w)


class Main(QMainWindow):
    """
    Main application window managing the overall UI and interactions.
    """

    def __init__(self):
        super().__init__()
        self.setWindowTitle("DnD 5e Encounter Builder (Qt)")
        init_db()
        self.session = SessionLocal()
        enc = self.session.execute(select(Encounter).order_by(Encounter.id.desc())).scalars().first()
        self.current_encounter = enc or self.upsert_encounter("New Encounter", 5, 4)

        # Monster views
        self.setDockNestingEnabled(True)
        self.setDockOptions(
            self.dockOptions()
            | QMainWindow.AllowTabbedDocks
            | QMainWindow.GroupedDragging
        )
        self._open_mon_views = {}
        self._open_mon_docks = {}
        self._open_statblocks_as_tabs = False

        # Left Dock (Monsters & Filters)
        left_widget = QWidget()
        left_lay = QVBoxLayout(left_widget)
        self.search_edit = QLineEdit()
        self.crmin_edit = QLineEdit()
        self.crmax_edit = QLineEdit()
        self.type_combo = QComboBox()
        self.source_combo = QComboBox()
        self.env_combo = QComboBox()
        self.qty_spin = QSpinBox();
        self.qty_spin.setRange(1, 99);
        self.qty_spin.setValue(1)

        self.type_combo.addItem("Any")
        for (val,) in self.session.execute(select(Monster.type).distinct()).all():
            if val: self.type_combo.addItem(val)
        self.source_combo.addItem("Any")
        for (val,) in self.session.execute(select(Monster.source).distinct()).all():
            if val: self.source_combo.addItem(val)
        self.env_combo.addItem("Any")
        for (val,) in self.session.execute(select(Monster.environment).distinct()).all():
            if val: self.env_combo.addItem(val)

        f1 = QHBoxLayout();
        f1.addWidget(QLabel("Search:"));
        f1.addWidget(self.search_edit)
        f2 = QHBoxLayout();
        f2.addWidget(QLabel("CR Min"));
        f2.addWidget(self.crmin_edit);
        f2.addWidget(QLabel("CR Max"));
        f2.addWidget(self.crmax_edit)
        f3 = QHBoxLayout();
        f3.addWidget(QLabel("Type"));
        f3.addWidget(self.type_combo);
        f3.addWidget(QLabel("Source"));
        f3.addWidget(self.source_combo);
        f3.addWidget(QLabel("Env"));
        f3.addWidget(self.env_combo)
        left_lay.addLayout(f1);
        left_lay.addLayout(f2);
        left_lay.addLayout(f3)

        self.mon_table = QTableView()
        self.mon_table.setSelectionBehavior(QTableView.SelectRows)
        self.mon_table.setSelectionMode(QTableView.ExtendedSelection)
        self.mon_table.activated.connect(self.open_monster_view)
        left_lay.addWidget(self.mon_table)

        btn_row = QHBoxLayout()
        self.btn_add_selected = QPushButton("Add Selected ➕");
        btn_row.addWidget(self.btn_add_selected)
        btn_row.addWidget(QLabel("Qty"));
        btn_row.addWidget(self.qty_spin)
        self.btn_new_mon = QPushButton("New Monster");
        btn_row.addWidget(self.btn_new_mon)
        self.btn_edit_mon = QPushButton("Edit Selected");
        btn_row.addWidget(self.btn_edit_mon)
        left_lay.addLayout(btn_row)

        left_lay.addWidget(QLabel("Groups"))
        g_row1 = QHBoxLayout()
        self.group_combo = QComboBox();
        g_row1.addWidget(self.group_combo)
        self.btn_add_group = QPushButton("Add Group ➕");
        g_row1.addWidget(self.btn_add_group)
        left_lay.addLayout(g_row1)
        g_row2 = QHBoxLayout()
        self.btn_new_group = QPushButton("New Group");
        g_row2.addWidget(self.btn_new_group)
        self.btn_edit_group = QPushButton("Edit Group");
        g_row2.addWidget(self.btn_edit_group)
        left_lay.addLayout(g_row2)

        left_dock = QDockWidget("Monsters & Filters", self)
        left_dock.setObjectName("dock_monsters_filters")
        left_dock.setWidget(left_widget)
        self.addDockWidget(Qt.LeftDockWidgetArea, left_dock)

        # Center
        center_widget = QWidget()
        cLay = QVBoxLayout(center_widget)
        top_row = QHBoxLayout()
        self.enc_name = QLineEdit(self.current_encounter.name or "New Encounter")
        self.party_level = QSpinBox();
        self.party_level.setRange(1, 20);
        self.party_level.setValue(self.current_encounter.party_level or 1)
        self.party_size = QSpinBox();
        self.party_size.setRange(1, 9);
        self.party_size.setValue(self.current_encounter.party_size or 4)
        self.btn_save_enc = QPushButton("Save/Update Encounter")
        top_row.addWidget(QLabel("Encounter Name"));
        top_row.addWidget(self.enc_name)
        top_row.addWidget(QLabel("Party Level"));
        top_row.addWidget(self.party_level)
        top_row.addWidget(QLabel("Party Size"));
        top_row.addWidget(self.party_size)
        top_row.addWidget(self.btn_save_enc)
        cLay.addLayout(top_row)

        self.enc_table = QTableView()
        self.enc_table.setSelectionBehavior(QTableView.SelectRows)
        self.enc_table.setSelectionMode(QTableView.SingleSelection)
        self.enc_table.activated.connect(self.open_encounter_entry_view)
        self.enc_table.setContextMenuPolicy(Qt.ActionsContextMenu)
        act_open_sb = QAction("Open Statblock", self)
        act_open_sb.triggered.connect(lambda: self.open_encounter_entry_view(self.enc_table.currentIndex()))
        self.enc_table.addAction(act_open_sb)
        cLay.addWidget(self.enc_table)

        self.btn_remove_entry = QPushButton("Remove Selected Entry")
        cLay.addWidget(self.btn_remove_entry)

        self.totals_lbl = QLabel("")
        self.diff_lbl = QLabel("")
        cLay.addWidget(self.totals_lbl);
        cLay.addWidget(self.diff_lbl)

        cLay.addWidget(QLabel("Notes:"))
        self.notes = QTextEdit(self.current_encounter.notes or "")
        cLay.addWidget(self.notes)

        # Party dock
        party_widget = QWidget();
        pLay = QVBoxLayout(party_widget)
        self.btn_edit_party = QPushButton("Edit Party Levels…")
        self.party_summary = QLabel("")
        pLay.addWidget(self.btn_edit_party);
        pLay.addWidget(self.party_summary)
        party_dock = QDockWidget("Party", self)
        party_dock.setObjectName("dock_party")
        party_dock.setWidget(party_widget)
        self.addDockWidget(Qt.RightDockWidgetArea, party_dock)

        self.setCentralWidget(center_widget)

        # Dedicated Tab Panel dock (hidden until needed)
        self.statblock_panel = StatblockTabPanel(self)
        self.statblock_panel_dock = QDockWidget("Statblocks", self)
        self.statblock_panel_dock.setObjectName("dock_statblock_panel")
        self.statblock_panel_dock.setWidget(self.statblock_panel)
        self.statblock_panel_dock.setAllowedAreas(
            Qt.RightDockWidgetArea | Qt.LeftDockWidgetArea | Qt.BottomDockWidgetArea)
        self.statblock_panel_dock.hide()
        self.addDockWidget(Qt.RightDockWidgetArea, self.statblock_panel_dock)

        # Menus
        menu = self.menuBar()
        fmenu = menu.addMenu("&File")
        act_import_csv = QAction("Import Bestiary CSV...", self, shortcut=QKeySequence("Ctrl+I"))
        act_export_enc = QAction("Export Encounter JSON...", self, shortcut=QKeySequence("Ctrl+E"))
        act_import_enc = QAction("Import Encounter JSON...", self, shortcut=QKeySequence("Ctrl+Shift+E"))
        act_export_db = QAction("Export FULL DB (JSON)...", self, shortcut=QKeySequence("Ctrl+D"))
        act_import_db = QAction("Import FULL DB (JSON)...", self, shortcut=QKeySequence("Ctrl+Shift+D"))
        act_print_pdf = QAction("Export Encounter PDF...", self, shortcut=QKeySequence("Ctrl+P"))
        act_quit = QAction("Quit", self)
        for a in [act_import_csv, act_export_enc, act_import_enc, act_export_db, act_import_db, act_print_pdf]:
            fmenu.addAction(a);
        fmenu.addSeparator();
        fmenu.addAction(act_quit)

        viewmenu = self.menuBar().addMenu("&View")
        act_tabify = QAction("Tabify Statblocks", self, shortcut=QKeySequence("Ctrl+T"))
        act_untabify = QAction("Untabify Statblocks", self, shortcut=QKeySequence("Ctrl+Shift+T"))
        act_toggle_open_tabs = QAction("Open New Statblocks as Tabs", self, checkable=True)
        act_toggle_open_tabs.setChecked(self._open_statblocks_as_tabs)

        viewmenu.addAction(act_tabify)
        viewmenu.addAction(act_untabify)
        viewmenu.addSeparator()
        viewmenu.addAction(act_toggle_open_tabs)

        act_tabify.triggered.connect(self.tabify_statblocks)
        act_untabify.triggered.connect(self.untabify_statblocks)
        act_toggle_open_tabs.toggled.connect(self.set_open_statblocks_as_tabs)

        act_save_layout = QAction("Save Layout", self, shortcut=QKeySequence("Ctrl+L"))
        act_restore_layout = QAction("Restore Layout", self, shortcut=QKeySequence("Ctrl+Shift+L"))
        act_reset_layout = QAction("Reset Layout", self)  # add a shortcut if you like

        viewmenu.addSeparator()
        viewmenu.addAction(act_save_layout)
        viewmenu.addAction(act_restore_layout)
        viewmenu.addAction(act_reset_layout)

        act_save_layout.triggered.connect(self.save_layout)
        act_restore_layout.triggered.connect(self.restore_layout)
        act_reset_layout.triggered.connect(self.reset_layout)

        act_norm = QAction("Normalize Statblock Layout", self)
        act_norm.triggered.connect(self.normalize_statblock_layout)
        viewmenu.addSeparator()
        viewmenu.addAction(act_norm)

        # Signals
        self.btn_add_selected.clicked.connect(self.add_selected_monsters)
        self.btn_new_mon.clicked.connect(self.create_monster_dialog)
        self.btn_edit_mon.clicked.connect(self.edit_selected_monster)
        self.btn_save_enc.clicked.connect(self.save_encounter)
        self.btn_remove_entry.clicked.connect(self.remove_selected_entry)
        self.btn_add_group.clicked.connect(self.add_selected_group)
        self.btn_new_group.clicked.connect(self.create_group)
        self.btn_edit_group.clicked.connect(self.edit_group_dialog)

        self.search_edit.textChanged.connect(self.refresh_monsters)
        self.crmin_edit.textChanged.connect(self.refresh_monsters)
        self.crmax_edit.textChanged.connect(self.refresh_monsters)
        self.type_combo.currentIndexChanged.connect(self.refresh_monsters)
        self.source_combo.currentIndexChanged.connect(self.refresh_monsters)
        self.env_combo.currentIndexChanged.connect(self.refresh_monsters)

        act_import_csv.triggered.connect(self.import_csv_dialog)
        act_export_enc.triggered.connect(self.export_encounter_json)
        act_import_enc.triggered.connect(self.import_encounter_json)
        act_export_db.triggered.connect(self.export_db_json)
        act_import_db.triggered.connect(self.import_db_json)
        act_print_pdf.triggered.connect(self.export_pdf)
        act_quit.triggered.connect(self.close)
        self.btn_edit_party.clicked.connect(self.edit_party_levels)

        self.refresh_groups()
        self.reload_models()
        QTimer.singleShot(0, self.restore_layout)

    # Helpers
    def list_monsters(self) -> List[Monster]:
        """
        List monsters based on current filters.
        """
        q = select(Monster).order_by(Monster.name.asc())
        s = self.search_edit.text().strip()
        if s:
            like = f"%{s}%"
            q = q.filter(Monster.name.ilike(like))
        type_f = self.type_combo.currentText()
        if type_f and type_f != "Any":
            q = q.filter(Monster.type == type_f)
        src_f = self.source_combo.currentText()
        if src_f and src_f != "Any":
            q = q.filter(Monster.source == src_f)
        env_f = self.env_combo.currentText()
        if env_f and env_f != "Any":
            q = q.filter(Monster.environment == env_f)
        mons = self.session.execute(q).scalars().all()

        lo = self.crmin_edit.text().strip()
        hi = self.crmax_edit.text().strip()
        if lo or hi:
            lo_v = float(lo) if lo else None
            hi_v = float(hi) if hi else None
            out = []
            for m in mons:
                v = cr_to_float(m.cr)
                if v is None and (lo_v is not None or hi_v is not None):
                    continue
                if lo_v is not None and (v is None or v < lo_v):
                    continue
                if hi_v is not None and (v is None or v > hi_v):
                    continue
                out.append(m)
            mons = out
        return mons

    def upsert_encounter(self, name: str, party_level: int, party_size: int) -> Encounter:
        """
        Create or update an encounter with the given name, party level, and size.
        """
        q = select(Encounter).filter(Encounter.name == name)
        enc = self.session.execute(q).scalars().first()
        if not enc:
            enc = Encounter(name=name, party_level=party_level, party_size=party_size)
            self.session.add(enc)
            self.session.commit()
        else:
            enc.party_level = party_level
            enc.party_size = party_size
            self.session.commit()
        return enc

    def refresh_monsters(self):
        """
        Refresh the monster list based on current filters.
        """
        mons = self.list_monsters()
        self.mon_model = MonsterTableModel(mons)
        self.mon_table.setModel(self.mon_model)
        self.mon_table.resizeColumnsToContents()

    def refresh_groups(self):
        """
        Refresh the list of groups.
        """
        self.group_combo.clear()
        names = [g.name for g in self.session.execute(select(Group).order_by(Group.name)).scalars().all()]
        self.group_combo.addItems(names)

    def reload_models(self):
        """
        Reload the encounter and monster models.
        """
        self.enc_model = EncounterTableModel(self.session, self.current_encounter)
        self.enc_table.setModel(self.enc_model)
        self.enc_table.resizeColumnsToContents()
        self.update_totals_and_party_summary()
        self.refresh_monsters()

    def update_totals_and_party_summary(self):
        """
        Update the encounter totals and party summary labels.
        """
        total_xp, mult, adjusted, th, diff, total_count = self.enc_model.calc_stats()
        self.totals_lbl.setText(
            f"Totals: XP={total_xp}  Adjusted XP={adjusted}  xMult={mult:.2f}  Monsters={total_count}")
        self.diff_lbl.setText(
            f"Difficulty: {diff}  |  Easy {th['easy']}  Med {th['medium']}  Hard {th['hard']}  Deadly {th['deadly']}")
        if self.current_encounter.party_json and self.current_encounter.party_json.get("levels"):
            lv = self.current_encounter.party_json["levels"]
            self.party_summary.setText(f"Mixed levels: {lv}")
        else:
            self.party_summary.setText(
                f"Uniform party: level {self.current_encounter.party_level}, size {self.current_encounter.party_size}")

    # Views
    def iter_statblock_docks(self):
        """
        Iterate over all currently-open monster docks.
        """
        for d in list(self._open_mon_docks.values()):
            if d and not d.isHidden():
                yield d

    def tabify_statblocks(self):
        """
        Move all statblock docks into the Tab Panel as tabs.
        """
        # Show panel
        if self.statblock_panel_dock.isHidden():
            self.statblock_panel_dock.show()

        # Move every open dock's widget into tabs
        for mid, dock in list(self._open_mon_docks.items()):
            if dock and dock.parent() is not None:
                w = dock.widget()
                dock.setWidget(None)
                dock.close()  # auto removes from registry via destroyed hook if you set one; ensure removal:
                self._open_mon_docks.pop(mid, None)
                m = self.session.get(Monster, mid)
                if m:
                    self.statblock_panel.add_viewer(m, w)

        self._open_statblocks_as_tabs = True
        self.statblock_panel_dock.raise_()
        self.statblock_panel_dock.activateWindow()

    def untabify_statblocks(self):
        """
        Pop every tab out into its own dock.
        """
        # Copy list of tabs first (ids) to avoid index thrash
        ids = list(self.statblock_panel._id_to_idx.keys())
        for mid in ids:
            w = self.statblock_panel.remove_viewer(mid)
            if w:
                self._create_dock_from_viewer(mid, w)

        # You can hide the panel if empty
        if self.statblock_panel.tabs.count() == 0:
            self.statblock_panel_dock.hide()
        self._open_statblocks_as_tabs = False

    def set_open_statblocks_as_tabs(self, on: bool):
        """
        Set whether new statblocks should open as tabs.
        """
        self._open_statblocks_as_tabs = bool(on)
        if on and self.statblock_panel_dock.isHidden():
            self.statblock_panel_dock.show()

    # Actions
    def add_selected_monsters(self):
        """
        Add selected monsters to the current encounter.
        """
        sel = self.mon_table.selectionModel().selectedRows()
        qty = self.qty_spin.value()
        for mi in sel:
            m = self.mon_model.monster_at(mi.row())
            if not m: continue
            e = EncounterEntry(encounter_id=self.current_encounter.id, monster_id=m.id, quantity=qty)
            self.session.add(e)
        self.session.commit()
        self.session.refresh(self.current_encounter)
        self.reload_models()
        QTimer.singleShot(0, self.restore_layout)

    def create_monster_dialog(self):
        """
        Open a dialog to create a new monster.
        """
        dlg = MonsterEditor(self.session, None, self)
        if dlg.exec():
            self.refresh_monsters()

    def edit_selected_monster(self):
        """
        Open a dialog to edit the selected monster.
        """
        sel = self.mon_table.selectionModel().selectedRows()
        if not sel:
            QMessageBox.information(self, "Info", "Select a monster first.")
            return
        m = self.mon_model.monster_at(sel[0].row())
        if not m:
            return
        m = self.session.get(Monster, m.id)
        dlg = MonsterEditor(self.session, m, self)
        if dlg.exec():
            self.refresh_monsters()
            self.reload_models()
            QTimer.singleShot(0, self.restore_layout)

    def open_monster_by_id(self, monster_id: int):
        """
        Open a monster view by its ID.
        """
        m = self.session.get(Monster, monster_id)
        if not m:
            return

        if getattr(self, "_open_statblocks_as_tabs", False):
            # TAB MODE: ensure panel visible and add/focus tab
            if self.statblock_panel_dock.isHidden():
                self.statblock_panel_dock.show()
            if not self.statblock_panel.has(monster_id):
                viewer = self._make_viewer_widget(m)
                self.statblock_panel.add_viewer(m, viewer)
            else:
                self.statblock_panel.focus(monster_id)
            self.statblock_panel_dock.raise_()
            self.statblock_panel_dock.activateWindow()
            return

        # MULTI-DOCK MODE: create or focus individual dock
        dock = self._open_mon_docks.get(monster_id)
        if dock and dock.parent() is not None:
            dock.raise_();
            dock.activateWindow();
            return

        viewer = self._make_viewer_widget(m)
        self._create_dock_from_viewer(monster_id, viewer)

    def open_monster_view(self, index):
        """
        Open a monster view for the selected monster.
        """
        m = self.mon_model.monster_at(index.row())
        if m:
            self.open_monster_by_id(m.id)

    def open_encounter_entry_view(self, index):
        """
        Open a view for the selected encounter entry.
        """
        ee = self.enc_model.entry_at(index.row())
        if not ee:
            return

        if ee.monster_id:
            self.open_monster_by_id(ee.monster_id)
            return

        if ee.group_id:
            # Open all unique monsters in the group (once each)
            g = self.session.get(Group, ee.group_id)
            if not g:
                return
            seen = set()
            for gm in g.members:
                mid = gm.monster_id
                if mid and mid not in seen:
                    self.open_monster_by_id(mid)
                    seen.add(mid)

    def save_encounter(self):
        """
        Save the current encounter to the database.
        """
        self.current_encounter = self.upsert_encounter(self.enc_name.text() or "New Encounter",
                                                       self.party_level.value(), self.party_size.value())
        self.current_encounter.notes = self.notes.toPlainText()
        self.session.commit()
        self.reload_models()
        QTimer.singleShot(0, self.restore_layout)

    def remove_selected_entry(self):
        """
        Remove the selected entry from the encounter.
        """
        sel = self.enc_table.selectionModel().selectedRows()
        if not sel:
            return
        idx = sel[0].row()
        ee = self.enc_model.entry_at(idx)
        if not ee: return
        self.session.delete(ee)
        self.session.commit()
        self.session.refresh(self.current_encounter)
        self.reload_models()
        QTimer.singleShot(0, self.restore_layout)

    def add_selected_group(self):
        """
        Add the selected group to the current encounter.
        """
        gname = self.group_combo.currentText().strip()
        if not gname:
            return
        g = self.session.execute(select(Group).filter(Group.name == gname)).scalars().first()
        if g:
            e = EncounterEntry(encounter_id=self.current_encounter.id, group_id=g.id, quantity=1)
            self.session.add(e)
            self.session.commit()
            self.session.refresh(self.current_encounter)
            self.reload_models()
            QTimer.singleShot(0, self.restore_layout)

    def create_group(self):
        """
        Create a new group.
        """
        name, ok = QInputDialog.getText(self, "New Group", "Group name:")
        if ok and name.strip():
            g = Group(name=name.strip())
            self.session.add(g)
            self.session.commit()
            self.refresh_groups()
            QTimer.singleShot(0, self.restore_layout)

    def edit_group_dialog(self):
        """
        Edit the selected group by adding a selected monster to it.
        """
        gname = self.group_combo.currentText().strip()
        if not gname:
            QMessageBox.information(self, "Info", "No groups to edit.")
            return
        g = self.session.execute(select(Group).filter(Group.name == gname)).scalars().first()
        if not g:
            return
        sel = self.mon_table.selectionModel().selectedRows()
        if not sel:
            QMessageBox.information(self, "Info",
                                    "Select a monster on the left first, then click Edit Group to add it.")
            return
        msel = self.mon_model.monster_at(sel[0].row())
        if not msel:
            return
        qty = self.qty_spin.value()
        self.session.add(GroupMonster(group_id=g.id, monster_id=msel.id, quantity=qty))
        self.session.commit()
        QMessageBox.information(self, "Group Updated", f"Added {qty}x {msel.name} to {g.name}.")

    def import_csv_dialog(self):
        """
        Import monsters from a CSV file.
        """
        path, _ = QFileDialog.getOpenFileName(self, "Select Bestiary CSV", "", "CSV Files (*.csv)")
        if not path:
            return
        try:
            importer.import_bestiary(path)
            self.refresh_monsters()
            QMessageBox.information(self, "Import", "Import complete.")
        except Exception as e:
            QMessageBox.critical(self, "Import failed", str(e))

    def export_encounter_json(self):
        """
        Export the current encounter to a JSON file.
        """
        path, _ = QFileDialog.getSaveFileName(self, "Save encounter JSON", "", "JSON (*.json)")
        if not path: return
        data = {
            "name": self.current_encounter.name,
            "party_level": self.current_encounter.party_level,
            "party_size": self.current_encounter.party_size,
            "notes": self.current_encounter.notes,
            "party_json": self.current_encounter.party_json,
            "entries": []
        }
        for e in self.current_encounter.entries:
            data["entries"].append({
                "monster_id": e.monster_id,
                "group_id": e.group_id,
                "quantity": e.quantity,
                "initiative": e.initiative,
                "hp": e.hp,
                "notes": e.notes
            })
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        QMessageBox.information(self, "Export", "Encounter exported.")

    def import_encounter_json(self):
        """
        Import an encounter from a JSON file.
        """
        path, _ = QFileDialog.getOpenFileName(self, "Open encounter JSON", "", "JSON (*.json)")
        if not path: return
        with open(path, "r", encoding="utf-8") as f:
            ed = json.load(f)
        self.current_encounter = self.upsert_encounter(ed.get("name", "Imported Encounter"), ed.get("party_level", 1),
                                                       ed.get("party_size", 4))
        self.current_encounter.notes = ed.get("notes")
        self.current_encounter.party_json = ed.get("party_json")
        for ee in list(self.current_encounter.entries):
            self.session.delete(ee)
        self.session.commit()
        for ent in ed.get("entries", []):
            self.session.add(EncounterEntry(
                encounter_id=self.current_encounter.id,
                monster_id=ent.get("monster_id"),
                group_id=ent.get("group_id"),
                quantity=ent.get("quantity", 1),
                initiative=ent.get("initiative"),
                hp=ent.get("hp"),
                notes=ent.get("notes"),
            ))
        self.session.commit()
        self.reload_models()
        QTimer.singleShot(0, self.restore_layout)
        QMessageBox.information(self, "Import", "Encounter imported.")

    def export_db_json(self):
        """
        Export the entire database to a JSON file.
        """
        path, _ = QFileDialog.getSaveFileName(self, "Save FULL DB JSON", "", "JSON (*.json)")
        if not path: return
        export_db(path)
        QMessageBox.information(self, "Export", "DB exported.")

    def import_db_json(self):
        """
        Import a database from a JSON file.
        """
        path, _ = QFileDialog.getOpenFileName(self, "Open FULL DB JSON", "", "JSON (*.json)")
        if not path: return
        import_db(path, merge=True)
        self.refresh_monsters()
        self.refresh_groups()
        self.reload_models()
        QTimer.singleShot(0, self.restore_layout)
        QMessageBox.information(self, "Import", "DB imported.")

    def edit_party_levels(self):
        """
        Edit the party levels for the current encounter.
        """
        existing = []
        if self.current_encounter.party_json and self.current_encounter.party_json.get("levels"):
            existing = self.current_encounter.party_json["levels"]
        text, ok = QInputDialog.getText(self, "Party Levels", "Comma-separated levels (e.g., 3,3,4,5):",
                                        text=",".join(str(x) for x in existing))
        if ok:
            levels = []
            for tok in text.split(","):
                tok = tok.strip()
                if not tok: continue
                try:
                    v = int(tok)
                    if 1 <= v <= 20:
                        levels.append(v)
                except:
                    pass
            self.current_encounter.party_json = {"levels": levels} if levels else None
            if levels:
                self.current_encounter.party_level = max(levels)
                self.current_encounter.party_size = len(levels)
            self.session.commit()
            self.reload_models()
            QTimer.singleShot(0, self.restore_layout)

    def export_pdf(self):
        """
        Export the current encounter to a PDF file.
        """
        path, _ = QFileDialog.getSaveFileName(self, "Export Encounter PDF", "", "PDF (*.pdf)")
        if not path: return
        total_xp, mult, adjusted, th, diff, total_count = self.enc_model.calc_stats()
        rows_html = ""
        for e in self.current_encounter.entries:
            label = ""
            if e.monster_id:
                m = self.session.get(Monster, e.monster_id)
                label = m.name if m else "(missing)"
                cr = (m.cr if m else "")
                typ = (m.type if m else "")
                src = (m.source if m else "")
            elif e.group_id:
                g = self.session.get(Group, e.group_id)
                label = f"[Group] {g.name if g else '(missing)'}"
                cr, typ, src = "—", "—", ""
            rows_html += f"<tr><td>{e.quantity}</td><td>{label}</td><td>{cr}</td><td>{typ}</td><td>{src}</td><td>{e.initiative or ''}</td><td>{e.hp or ''}</td><td>{(e.notes or '').replace('<', '<').replace('>', '>')}</td></tr>"
        party_desc = ""
        if self.current_encounter.party_json and self.current_encounter.party_json.get("levels"):
            party_desc = f"Mixed levels: {self.current_encounter.party_json['levels']}"
        else:
            party_desc = f"Uniform party: L{self.current_encounter.party_level} x {self.current_encounter.party_size}"
        html = f"""
        <h2>{self.current_encounter.name}</h2>
        <p>{party_desc}</p>
        <p><b>Totals</b>: XP={total_xp} | Adjusted XP={adjusted} (x{mult:.2f}) | Monsters={total_count} | Difficulty={diff}</p>
        <p><b>Thresholds</b>: Easy {th['easy']}   Medium {th['medium']}   Hard {th['hard']}   Deadly {th['deadly']}</p>
        <h3>Entries</h3>
        <table border="1" cellspacing="0" cellpadding="4">
        <tr><th>Qty</th><th>Name/Group</th><th>CR/—</th><th>Type</th><th>Source</th><th>Init</th><th>HP</th><th>Notes</th></tr>
        {rows_html}
        </table>
        <h3>Notes</h3>
        <pre>{(self.current_encounter.notes or '').replace('<', '<').replace('>', '>')}</pre>
        """
        doc = QTextDocument()
        doc.setHtml(html)
        printer = QPrinter(QPrinter.HighResolution)
        printer.setOutputFormat(QPrinter.PdfFormat)
        printer.setOutputFileName(path)
        doc.print_(printer)
        QMessageBox.information(self, "PDF", "Encounter exported to PDF.")

    # ---- Layout persistence (window + docks/tabs) ----
    def _settings(self) -> QSettings:
        """
        Get the QSettings object for storing application settings.
        """
        return QSettings()

    def restore_layout(self):
        """
        Restore the window and dock layout from settings.
        """
        s = QSettings()
        geom = s.value("main/geometry", QByteArray(), type=QByteArray)
        state = s.value("main/windowState", QByteArray(), type=QByteArray)
        if not geom.isEmpty():
            self.restoreGeometry(geom)
        if not state.isEmpty():
            self.restoreState(state, version=1)

    def save_layout(self):
        """
        Save the current window and dock layout to settings.
        """
        s = QSettings()
        s.setValue("main/geometry", self.saveGeometry())
        s.setValue("main/windowState", self.saveState(1))

    def reset_layout(self):
        """
        Reset the window and dock layout to default.
        """
        s = self._settings()
        s.remove("main")  # remove the 'main/*' subtree
        self.restoreState(QByteArray())  # drop all dock placements/tabs
        self.resize(1400, 900)

    def closeEvent(self, event):
        """
        Handle the close event to save layout.
        """
        try:
            self.save_layout()
        finally:
            super().closeEvent(event)

    # ---- Dock stability helpers ----
    def _dock_settings(self):
        """
        Central place for layout guards.
        """
        if not hasattr(self, "_layout_guard"):
            self._layout_guard = False
        return self._layout_guard

    def _set_dock_guard(self, on: bool):
        """
        Set the dock layout guard.
        """
        self._layout_guard = bool(on)

    def _normalize_dock(self, dock: QDockWidget):
        """
        Ensure a dock is in a sane state before layout operations.
        """
        if dock.isFloating():
            dock.setFloating(False)
        # Never keep AlwaysOnTop when docked
        flags = dock.windowFlags()
        if flags & Qt.WindowStaysOnTopHint:
            dock.setWindowFlags(flags & ~Qt.WindowStaysOnTopHint)
            dock.show()

    def _make_viewer_widget(self, monster):
        """
        Create a viewer widget for a monster.
        """
        return MonsterViewerDock(monster, self)

    def _create_dock_from_viewer(self, monster_id: int, viewer_widget: QWidget):
        """
        Create a dock from a viewer widget.
        """
        m = self.session.get(Monster, monster_id)
        if not m:
            return
        dock = QDockWidget(m.name or "Monster", self)
        dock.setObjectName(f"monster_dock_{monster_id}")
        dock.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea | Qt.BottomDockWidgetArea)
        dock.setFeatures(
            QDockWidget.DockWidgetMovable | QDockWidget.DockWidgetClosable | QDockWidget.DockWidgetFloatable)
        dock.setWidget(viewer_widget)
        self.addDockWidget(Qt.RightDockWidgetArea, dock)
        self._open_mon_docks[monster_id] = dock
        dock.destroyed.connect(lambda _=None, mid=monster_id: self._open_mon_docks.pop(mid, None))
        dock.show()

    def _create_or_get_statblock_dock(self, monster: Monster) -> QDockWidget:
        """
        Create once, reuse afterwards. Avoids duplicate addDockWidget/tabify loops.
        """
        d = self._open_mon_docks.get(monster.id)
        if d and d.parent() is not None:
            return d

        viewer = MonsterViewerDock(monster, self)
        dock = QDockWidget(monster.name or "Monster", self)
        dock.setObjectName(f"monster_dock_{monster.id}")
        dock.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea | Qt.BottomDockWidgetArea)
        dock.setFeatures(
            QDockWidget.DockWidgetMovable | QDockWidget.DockWidgetClosable | QDockWidget.DockWidgetFloatable)
        dock.setWidget(viewer)

        # Keep registry tidy
        self._open_mon_docks[monster.id] = dock
        dock.destroyed.connect(lambda _=None, mid=monster.id: self._open_mon_docks.pop(mid, None))

        # If it becomes docked again, strip any on-top hints (pin is meaningless while docked)
        dock.topLevelChanged.connect(lambda floating, d=dock: (None if floating else self._normalize_dock(d)))

        # Add once; tabify decision below
        self.addDockWidget(Qt.RightDockWidgetArea, dock)
        return dock

    def _safe_tabify(self, base: QDockWidget, other: QDockWidget):
        """
        Tabify with guard + normalization to avoid bad states.
        """
        if base is other:
            return
        self._normalize_dock(base)
        self._normalize_dock(other)
        self.tabifyDockWidget(base, other)

    def _normalize_for_tabify(self, docks, target_area=None):
        """
        Force all docks to be docked in the same area, strip on-top flags.
        """
        if not docks:
            return None

        # Pick a base dock: prefer an already-docked one if possible
        base = None
        for d in docks:
            if not d.isHidden() and not d.isFloating():
                base = d
                break
        if base is None:
            base = docks[0]

        # Decide target area
        if target_area is None:
            target_area = self.dockWidgetArea(base)
            if target_area == Qt.NoDockWidgetArea:
                target_area = Qt.RightDockWidgetArea

        # Normalize each dock into the same area
        for d in docks:
            # Clear AlwaysOnTop (pin) when (re)docking
            flags = d.windowFlags()
            if flags & Qt.WindowStaysOnTopHint:
                d.setWindowFlags(flags & ~Qt.WindowStaysOnTopHint)
            d.setFloating(False)
            self.addDockWidget(target_area, d)
            d.show()

        return base

    def _ensure_not_already_tabified(self, base, d):
        """
        Only tabify if 'd' isn't already in the same tab bar as 'base'.
        """
        if base is d:
            return False
        siblings = set(self.tabifiedDockWidgets(base))
        return d not in siblings

    def normalize_statblock_layout(self):
        """
        Normalize the layout of statblock docks.
        """
        docks = [d for d in self.iter_statblock_docks()]
        if not docks:
            return
        self.setUpdatesEnabled(False)
        self._set_dock_guard(True)
        try:
            for d in docks:
                self._normalize_dock(d)
                self.addDockWidget(Qt.RightDockWidgetArea, d)
            # If user prefers tabs by default, stack them now
            if getattr(self, "_open_statblocks_as_tabs", False) and len(docks) > 1:
                base = docks[0]
                for d in docks[1:]:
                    self._safe_tabify(base, d)
        finally:
            self._set_dock_guard(False)
            self.setUpdatesEnabled(True)


def main():
    """
    Entry point for the application.
    """
    app = QApplication(sys.argv)

    # These names define where QSettings is stored on each OS
    QCoreApplication.setOrganizationName("EncounterBuilder")
    QCoreApplication.setApplicationName("EncounterBuilderQt")

    win = Main()
    win.resize(1400, 900)
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
