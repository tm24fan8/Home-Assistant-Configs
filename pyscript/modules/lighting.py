from stubs.pyscript_builtins import state, log
from stubs.pyscript_generated import scene
from time_stuff import timer_duration

EARLY_NIGHT_MODE = "binary_sensor.early_night_mode"

def get_adaptive_fade(adaptive_switch: str, fallback_brightness: int = 70, fallback_fade: int = 300) -> tuple[int, int]:
    """
    Get the adaptive fade values for the specified adaptive lighting switch.

    Args:
        adaptive_switch (str): The entity ID of the adaptive lighting switch.

    Returns:
        tuple[int | None, int | None]: The brightness and fade delay values.
    """
    try:
        adaptive = state.getattr(adaptive_switch) or {}
        brightness_attr = adaptive.get("brightness_pct")
        brightness = int(brightness_attr) if brightness_attr is not None else fallback_brightness

        fade_entity = (
            "input_number.wakeup_lights_fade_night"
            if state.get(EARLY_NIGHT_MODE) == 'on'
            else "input_number.wakeup_lights_fade_day"
        )
        fade_delay = timer_duration(fade_entity) or fallback_fade
        return brightness, fade_delay
    except (ValueError, TypeError, NameError):
        log.warning("No usable adaptive lighting value found.")
        return fallback_brightness, fallback_fade

def backup_scenes(scene_id: str, entity_list: list[str]):
    """Backup the current state of the specified scene entities.

    Args:
        scene_id (str): The ID of the scene to create.
        entity_list (list[str]): The list of entity IDs to include in the scene.
    """
    snapshot_entities = ",".join(entity_list)
    scene.create(scene_id=scene_id, snapshot_entities=snapshot_entities)
