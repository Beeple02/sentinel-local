from sentinel.health import HealthSnapshot, process_memory_mb


def test_process_memory_is_available_and_reported():
    memory_mb = process_memory_mb()
    assert memory_mb > 0

    message = HealthSnapshot(1.0, 15.0, 3.5, 2, True, process_memory_mb=memory_mb).as_message()
    assert message["process_memory_mb"] == memory_mb
