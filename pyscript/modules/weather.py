from stubs.pyscript_builtins import state, log

OUTDOOR_TEMP_ENTITIES = [
    "sensor.home_tempest_temperature",
    "sensor.kdfi_temperature",
    "sensor.pirateweather_temperature",
    "sensor.openweathermap_temperature",
    "sensor.home_temperature"]

def get_temp(entity_id: str) -> float | None:
    """
    Get the temperature reading from the specified entity.

    Args:
        entity_id (str): The entity ID of the temperature sensor.

    Returns:
        float | None: The temperature value if available, otherwise None.
    """
    try:
        return float(state.get(entity_id))
    except (ValueError, TypeError, NameError):
        log.warning(f"{entity_id} has no usable reading.")
        return None

def get_outdoor_temp() -> float | None:
    """
    Get the outdoor temperature from the available sensors.

    Returns:
        float | None: The temperature value if available, otherwise None.
    """
    for entity_id in OUTDOOR_TEMP_ENTITIES:
        temp = get_temp(entity_id)
        if isinstance(temp, (int, float)):
            return float(temp)
    return None

def heat_warning_danger() -> bool:
    """Returns True if the `danger` state attribute of the heat warning sensor is 'Extreme'."""
    _hw = state.get("binary_sensor.heat_warning")
    if _hw is not None:
        return _hw.get("danger") == "Extreme"
    return False
