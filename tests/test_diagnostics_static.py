"""Static tests for diagnostics redaction (HA is not installed locally)."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIAGNOSTICS = ROOT / "custom_components/ecovacs/diagnostics.py"
SOURCE = DIAGNOSTICS.read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)

VISIBLE_KEYS = {"class", "deviceName", "company", "model"}
EXPECTED_REDACTED = {"resource", "btMac", "nick", "pid", "materialNo"}


def _string_literals(node):
    return {
        child.value
        for child in ast.walk(node)
        if isinstance(child, ast.Constant) and isinstance(child.value, str)
    }


def _set_assignments():
    """Map assigned names to the string literals in their set expressions."""
    result = {}
    for node in ast.walk(TREE):
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
            if isinstance(target, ast.Name):
                result[target.id] = node.value
    return result


def _effective_redaction_literals():
    """Return string literals in the not-supported redaction expression."""
    assignments = _set_assignments()
    for name, value in assignments.items():
        if "NOT_SUPPORTED" in name:
            literals = _string_literals(value)
            for child in ast.walk(value):
                if isinstance(child, ast.Name) and child.id in assignments:
                    literals |= _string_literals(assignments[child.id])
            return literals
    raise AssertionError("No NOT_SUPPORTED redaction constant found")


def test_diagnostics_exposes_not_supported_devices_key():
    found = False
    for node in ast.walk(TREE):
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            if (
                isinstance(target, ast.Subscript)
                and isinstance(target.value, ast.Name)
                and target.value.id == "diag"
                and isinstance(target.slice, ast.Constant)
                and target.slice.value == "not_supported_devices"
            ):
                found = True
                rendered = ast.unparse(node.value)
                assert "async_redact_data" in rendered
                assert "controller.not_supported_devices" in rendered
    assert found, 'diag["not_supported_devices"] assignment not found'


def test_not_supported_redaction_covers_sensitive_fields():
    literals = _effective_redaction_literals()
    assert EXPECTED_REDACTED <= literals
    # "name" must be redacted (via literal or CONF_NAME in REDACT_DEVICE).
    assert "name" in literals or "CONF_NAME" in SOURCE


def test_visible_diagnostic_fields_are_not_redacted():
    redacted = set()
    for node in ast.walk(TREE):
        if isinstance(node, ast.Set):
            redacted |= _string_literals(node)
    assert VISIBLE_KEYS.isdisjoint(redacted)
