"""
ui.expression_builder - a custom filter-expression builder widget, built
from scratch after confirming no existing QGIS widget was a genuine fit:
QgsExpressionBuilderWidget produces QGIS-expression syntax (a different
language from the CQL our own direct queries need); QgsQueryBuilder and
the real QGIS-native "SQL Query Composer" used for WFS's own "Build
Query" button (QgsSQLComposerDialog) both require - or in the latter
case, are not even exposed to Python at all.

Layout: two sections.
  - Top: a Fields list (real layer fields only) and, alongside it, a
    filterable Values list, populated on demand via "Load some"/"Load
    all" buttons for whichever single field is selected.
  - Bottom: a SQL expression editor (QgsCodeEditorSQL - a real,
    QScintilla-based widget with working SQL syntax highlighting and
    autocompletion already built in) where the actual WHERE-clause
    expression is written directly, in SQLite syntax.

Two special tokens are supported as plain literal text substitutions,
not real QGIS expression evaluation (confirmed necessary: QGIS's own
`@map_extent` variable is documented as unavailable inside a comparable
SQL execution context, so relying on QGIS's built-in variable
resolution here would be unconfirmed at best):
  - `$geom` - substituted with the actual geometry field name.
  - `@map_extent` - substituted with the current map canvas extent.

Sample/all value loading requires a real QgsVectorLayer (confirmed:
QgsExpressionBuilderWidget.loadFieldsAndValues() has been a documented
no-op since QGIS 3.14 - the real mechanism is QgsVectorLayer.uniqueValues()
against an actual layer). Since WFS query rows are plain dicts, not a
real layer, an in-memory ("memory" provider, geometry type "None" since
only attribute values are needed here) layer is built from whatever rows
are currently available.
"""

from typing import Callable, List, Optional

from qgis.core import QgsFeature, QgsField, QgsVectorLayer
from qgis.gui import QgsCodeEditorSQL
from qgis.PyQt.QtCore import QVariant
from qgis.PyQt.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


from sigate.api.filters import (  # noqa: F401  (the widget and its tests import them from here)
    GEOM_TOKEN,
    MAP_EXTENT_TOKEN,
    normalize_spatial_function_names,
    substitute_tokens,
    substitute_tokens_for_qgis,
)

# Sample size for "Load some", as opposed to "Load all" (no limit).
DEFAULT_SAMPLE_SIZE = 25

# A starting set of spatial predicate functions, registered as extra
# keywords in the SQL editor for highlighting/autocompletion. Confirmed,
# after a real reported failure ("ST_Within($geom,@map_extent) error 400
# bad request"), that neither of this expression's two real targets uses
# SQLite/SpatiaLite/PostGIS-style "ST_"-prefixed function names: GeoServer's
# CQL_FILTER uses bare WITHIN/INTERSECTS/... (confirmed against GeoServer's
# own ECQL documentation), and QGIS's own native expression engine uses
# bare, lowercase within()/intersects()/... (confirmed against QGIS's own
# expression function reference) - "ST_Within" is valid in neither
# language, despite looking like ordinary SQL. Named here without the
# prefix specifically so the editor's own suggestions are something that
# actually works, not just something that looks like standard SQL.
DEFAULT_SPATIAL_FUNCTIONS = [
    "WITHIN",
    "INTERSECTS",
    "CONTAINS",
    "DWITHIN",
    "BBOX",
    "OVERLAPS",
    "TOUCHES",
    "DISJOINT",
]


def _string_field(name: str) -> QgsField:
    """Builds a String-typed QgsField without QGIS 3.38+'s deprecation
    warning (QgsField(name, QVariant.String) - QGIS switched to a
    QMetaType.Type-based constructor overload in 3.38, per
    https://api.qgis.org/api/deprecated.html). That overload may not
    exist on every QGIS the plugin could be run on (qgisMinimumVersion is
    3.40 in metadata.txt, which has it, but the fallback costs nothing) -
    tries the new constructor first and falls back to the old one on any
    failure (an old QGIS with no such overload raises at the QgsField(...)
    call itself, not just a warning) rather than branching on a QGIS
    version string, which would need updating every time support range
    changes."""
    try:
        from qgis.PyQt.QtCore import QMetaType

        return QgsField(name, QMetaType.Type.QString)
    except Exception:
        return QgsField(name, QVariant.String)


def build_memory_layer_from_rows(
    fieldnames: List[str],
    rows: List[dict],
    layer_name: str = "expression_builder_sample",
):
    """Builds a real, in-memory QgsVectorLayer from plain dict rows, so
    QgsVectorLayer.uniqueValues() - the confirmed, current mechanism for
    sample/all value loading - has something real to operate on. No
    geometry is attached (geometry type "None"): only attribute values
    are needed here, not spatial data.

    Fields are added via the provider API (QgsField/addAttributes)
    rather than encoded into the memory provider's own connection-string
    syntax ("field=NAME:TYPE&field=..."), which has no escaping
    mechanism for characters that syntax itself uses as delimiters ('&',
    '=') - a real WFS field/attribute name containing either would
    silently corrupt the string, leaving the resulting layer's actual
    field names mismatched against `fieldnames`, and later value-loading
    lookups (fields().lookupField(name)) failing to find the field at
    all. Adding fields via the API sidesteps the connection-string
    escaping question entirely rather than attempting to sanitize or
    escape names into it."""
    layer = QgsVectorLayer("None", layer_name, "memory")
    provider = layer.dataProvider()
    provider.addAttributes([_string_field(name) for name in fieldnames])
    layer.updateFields()
    features = []
    for row in rows:
        feature = QgsFeature()
        feature.setAttributes([row.get(name, "") for name in fieldnames])
        features.append(feature)
    if features:
        provider.addFeatures(features)
    layer.updateExtents()
    return layer


class ExpressionBuilderWidget(QWidget):
    """The composite fields/values/expression-editor widget."""

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        get_canvas_extent_wkt: Optional[Callable[[], str]] = None,
    ) -> None:
        super().__init__(parent)
        # Injected rather than importing iface/canvas directly, keeping
        # this widget testable without a real map canvas - a test can
        # supply a fixed extent; the real plugin supplies the live one.
        self.get_canvas_extent_wkt = get_canvas_extent_wkt
        self.fieldnames: List[str] = []
        self.geometry_field_name: str = "geom"
        self._memory_layer: Optional[QgsVectorLayer] = None
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        top_row = QHBoxLayout()

        fields_col = QVBoxLayout()
        fields_col.addWidget(QLabel(self.tr("Fields")))
        self.fields_list = QListWidget(self)
        self.fields_list.itemDoubleClicked.connect(self._on_field_double_clicked)
        self.fields_list.currentItemChanged.connect(self._on_field_selection_changed)
        fields_col.addWidget(self.fields_list)
        top_row.addLayout(fields_col)

        values_col = QVBoxLayout()
        values_col.addWidget(QLabel(self.tr("Values")))
        self.value_filter_edit = QLineEdit(self)
        self.value_filter_edit.setPlaceholderText(self.tr("Filter values..."))
        self.value_filter_edit.textChanged.connect(self._apply_value_filter)
        values_col.addWidget(self.value_filter_edit)
        self.values_list = QListWidget(self)
        self.values_list.itemDoubleClicked.connect(self._on_value_double_clicked)
        values_col.addWidget(self.values_list)
        self.values_status_label = QLabel(self)
        values_col.addWidget(self.values_status_label)
        load_buttons_row = QHBoxLayout()
        self.load_some_button = QPushButton(self.tr("Load some"), self)
        self.load_some_button.setEnabled(False)
        self.load_some_button.clicked.connect(self._load_sample_values)
        load_buttons_row.addWidget(self.load_some_button)
        self.load_all_button = QPushButton(self.tr("Load all"), self)
        self.load_all_button.setEnabled(False)
        self.load_all_button.clicked.connect(self._load_all_values)
        load_buttons_row.addWidget(self.load_all_button)
        values_col.addLayout(load_buttons_row)
        top_row.addLayout(values_col)

        layout.addLayout(top_row)

        token_row = QHBoxLayout()
        token_row.addWidget(QLabel(self.tr("Insert:")))
        geom_token_button = QPushButton(GEOM_TOKEN, self)
        geom_token_button.clicked.connect(lambda: self._insert_text(GEOM_TOKEN))
        token_row.addWidget(geom_token_button)
        extent_token_button = QPushButton(MAP_EXTENT_TOKEN, self)
        extent_token_button.clicked.connect(lambda: self._insert_text(MAP_EXTENT_TOKEN))
        token_row.addWidget(extent_token_button)
        token_row.addWidget(
            QLabel(
                self.tr(
                    "(both are substituted with real values when the expression is used)"
                )
            )
        )
        layout.addLayout(token_row)

        layout.addWidget(QLabel(self.tr("Expression (SQLite syntax):")))
        self.sql_editor = QgsCodeEditorSQL(self)
        self.sql_editor.setExtraKeywords(DEFAULT_SPATIAL_FUNCTIONS)
        layout.addWidget(self.sql_editor)

    # --------------------------------------------------------------- population

    def set_fields_and_rows(
        self, fieldnames: List[str], rows: List[dict], geometry_field_name: str = "geom"
    ) -> None:
        """(Re)populates the widget for a new feature type / query
        result: rebuilds the in-memory sample layer, refreshes the field
        list, and updates the SQL editor's known field names.

        Building the sample layer is wrapped defensively: a field name
        containing a character the memory provider's own connection-
        string syntax treats as a delimiter (e.g. '&' or '=' - real WFS
        field/attribute names have been observed to be unpredictable) can
        make the provider string unparseable. Any failure in this step is
        reported directly in values_status_label, and the field list
        still gets populated so raw SQL can still be typed manually even
        if sample-value loading itself is broken for a given dataset."""
        self.fieldnames = fieldnames
        self.geometry_field_name = geometry_field_name
        try:
            self._memory_layer = build_memory_layer_from_rows(fieldnames, rows)
            if not self._memory_layer.isValid():
                self._memory_layer = None
                self.values_status_label.setText(
                    self.tr(
                        "Could not build a sample layer for this data - value "
                        "loading below is unavailable, but fields can still be "
                        "typed into the expression manually."
                    )
                )
            else:
                self.values_status_label.setText("")
        except Exception as e:
            self._memory_layer = None
            self.values_status_label.setText(
                self.tr("Could not build a sample layer: {}").format(e)
            )
            from qgis.core import Qgis, QgsMessageLog

            QgsMessageLog.logMessage(
                f"Could not build sample layer from fieldnames={fieldnames!r}: {e!r}",
                "SIGate",
                Qgis.MessageLevel.Warning,
            )

        self.fields_list.clear()
        for name in fieldnames:
            self.fields_list.addItem(name)

        self.values_list.clear()
        self.load_some_button.setEnabled(False)
        self.load_all_button.setEnabled(False)

        self.sql_editor.setFieldNames(fieldnames)

    # --------------------------------------------------------------- fields / values

    def _current_field(self) -> Optional[str]:
        item = self.fields_list.currentItem()
        return item.text() if item else None

    def _on_field_selection_changed(
        self,
        _current: Optional[QListWidgetItem],
        _previous: Optional[QListWidgetItem],
    ) -> None:
        has_selection = self._current_field() is not None
        self.load_some_button.setEnabled(has_selection)
        self.load_all_button.setEnabled(has_selection)
        self.values_list.clear()
        self.values_status_label.setText("")

    def _on_field_double_clicked(self, item: QListWidgetItem) -> None:
        field = item.text()
        token = GEOM_TOKEN if field == self.geometry_field_name else field
        self._insert_text(token)

    def _on_value_double_clicked(self, item: QListWidgetItem) -> None:
        escaped = item.text().replace("'", "''")
        self._insert_text(f"'{escaped}'")

    def _load_values(self, limit: Optional[int]) -> None:
        """Loads distinct values for the selected field - both "Load
        some" and "Load all" always show distinct values, never raw
        duplicates (QgsVectorLayer.uniqueValues() deduplicates by
        design, matching QGIS's own native expression builder
        convention); they differ only in how many distinct values are
        shown - up to DEFAULT_SAMPLE_SIZE, or every one.

        Every way this can come up empty is reported explicitly in
        values_status_label rather than leaving the list silently
        unchanged."""
        field = self._current_field()
        if not field:
            return
        if self._memory_layer is None:
            self.values_status_label.setText(
                self.tr(
                    "No sample layer available for this data - see the message above."
                )
            )
            return
        field_index = self._memory_layer.fields().lookupField(field)
        if field_index < 0:
            self.values_status_label.setText(
                self.tr('Field "{}" was not found in the sample data.').format(field)
            )
            return
        try:
            if limit is not None:
                values = self._memory_layer.uniqueValues(field_index, limit)
            else:
                values = self._memory_layer.uniqueValues(field_index)
        except Exception as e:
            self.values_status_label.setText(
                self.tr("Could not load values: {}").format(e)
            )
            from qgis.core import Qgis, QgsMessageLog

            QgsMessageLog.logMessage(
                f"Could not load unique values for field {field!r}: {e!r}",
                "SIGate",
                Qgis.MessageLevel.Warning,
            )
            return
        self._all_loaded_values = sorted(str(v) for v in values)
        self._apply_value_filter()
        if not self._all_loaded_values:
            self.values_status_label.setText(
                self.tr('No values found for "{}" in the current sample.').format(field)
            )
        else:
            self.values_status_label.setText(
                self.tr("{} distinct value(s).").format(len(self._all_loaded_values))
            )

    def _load_sample_values(self) -> None:
        self._load_values(limit=DEFAULT_SAMPLE_SIZE)

    def _load_all_values(self) -> None:
        self._load_values(limit=None)

    def _apply_value_filter(self) -> None:
        needle = self.value_filter_edit.text().strip().lower()
        self.values_list.clear()
        for value in getattr(self, "_all_loaded_values", []):
            if needle and needle not in value.lower():
                continue
            self.values_list.addItem(value)

    # --------------------------------------------------------------- expression editor

    def _insert_text(self, text: str) -> None:
        self.sql_editor.insertText(text)
        self.sql_editor.setFocus()

    def expression_text(self) -> str:
        """The raw text as typed - special tokens are not substituted
        here; use resolved_expression_text() for that."""
        return self.sql_editor.text().strip()

    def resolved_expression_text(self) -> str:
        """The expression with $geom/@map_extent substituted with real
        values, ready to actually use. Canvas extent substitution is
        skipped (token left as-is) if no extent provider was supplied."""
        extent_wkt = (
            self.get_canvas_extent_wkt() if self.get_canvas_extent_wkt else None
        )
        return substitute_tokens(
            self.expression_text(), self.geometry_field_name, extent_wkt
        )

    def set_expression_text(self, text: str) -> None:
        self.sql_editor.setText(text)
