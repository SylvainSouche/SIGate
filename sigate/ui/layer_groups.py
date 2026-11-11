"""
ui.layer_groups - kept for the interface's imports; the code lives in
sigate.qgis_adapter.groups, which a third-party plugin can use as well.
"""

from sigate.qgis_adapter.groups import (  # noqa: F401
    _child_group,
    _scope,
    current_group_path,
    emit_in_scope,
    ensure_group,
    group_scope,
    move_layers_into_group,
)
