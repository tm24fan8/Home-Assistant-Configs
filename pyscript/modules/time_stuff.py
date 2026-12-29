from stubs.pyscript_builtins import log, state


def timer_duration(input_number: str) -> int | None:
    """
    Returns the duration of a timer as an integer.

    Args:
        input_number (str): The entity ID of the input_number representing the timer duration.

    Returns:
        int | None: The duration of the timer in seconds, or None if the value is not usable.
    """
    try:
        log.debug(f"Retrieving timer duration for {input_number}.")
        duration = int(float(state.get(input_number))) * 60
        log.debug(f"Timer duration for {input_number} is {duration} seconds.")
        return duration
    except (ValueError, TypeError, NameError):
        log.warning(f"{input_number} has no usable value.")
        return None