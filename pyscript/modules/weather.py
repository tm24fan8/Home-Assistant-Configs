from stubs.pyscript_builtins import state, log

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
