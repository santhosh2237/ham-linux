from ham_linux.actions import execute, open_path


def test_unknown_action_is_rejected():
    results = execute([{"action": "run", "command": "rm -rf /"}])
    assert not results[0].ok
    assert "Unsupported action" in results[0].message


def test_missing_path_is_rejected(tmp_path):
    result = open_path(str(tmp_path / "missing"))
    assert not result.ok
    assert "Path not found" in result.message


def test_non_object_action_is_rejected():
    result = execute([None])[0]
    assert not result.ok
    assert "Invalid action" in result.message


def test_missing_required_action_value_is_rejected():
    result = execute([{"action": "launch"}])[0]
    assert not result.ok
    assert result.message == "Missing required value: app"


def test_empty_required_action_value_is_rejected():
    result = execute([{"action": "say", "message": "  "}])[0]
    assert not result.ok
    assert result.message == "Missing required value: message"
