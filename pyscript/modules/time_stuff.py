from stubs.pyscript_builtins import state, log

def timer_duration(input_number: str) -> int | None:
    """
    Returns the duration of a timer as an integer.

    Args:
        input_number (str): The entity ID of the input_number representing the timer duration.

    Returns:
        int | None: The duration of the timer in seconds, or None if the value is not usable.
    """
    try:
        return int(float(state.get(input_number))) * 60
    except (ValueError, TypeError, NameError):
        log.warning(f"{input_number} has no usable value.")
        return None