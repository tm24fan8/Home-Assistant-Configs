from hass_users import get_user_info
from lighting import backup_scenes, get_adaptive_fade
from stubs.pyscript_builtins import (
    event_trigger,
    log,
    service,
    state,
    state_active,
    state_trigger,
    task,
)
from stubs.pyscript_generated import (
    adaptive_lighting,
    climate,
    fan,
    input_boolean,
    input_select,
    input_text,
    light,
    media_player,
    mqtt,
    script,
    switch,
    timer,
)
from time_stuff import timer_duration
from weather import get_temp

# Status entities
OCCUPIED = "binary_sensor.basement_occupied"
EARLY_NIGHT_MODE = "binary_sensor.early_night_mode"
NIGHT_MODE = "input_boolean.night_mode"
BASEMENT_DOOR = "binary_sensor.basement_studio_door"
FRONT_DOOR = "binary_sensor.front_door"
FRONT_DOORBELL = "binary_sensor.front_doorbell_ding_mqtt"
STREAMING_STATUS = "sensor.twitch_ironnerd24"

# Studio modes
GAMING_MODE = "input_boolean.gaming_mode"
RECLINER_MODE = "input_boolean.recliner_mode"
STUDIO_QUIET = "input_boolean.studio_quiet"
DO_NOT_DISTURB = "input_boolean.do_not_enter_basement_studio"
ALL_MODES = [GAMING_MODE, RECLINER_MODE, STUDIO_QUIET, DO_NOT_DISTURB]

# Temperature sensors
OUTDOOR_TEMP = "sensor.home_tempest_temperature"
TODAY_HIGH_TEMP = "sensor.todays_high_temp"
BASEMENT_TEMP = "sensor.basement_studio_temperature"

# Control entities
LIGHTS_HANDLING = "input_boolean.basement_lights_handling"
HEATER_ALLOWED = "input_boolean.basement_studio_heat_allowed"
ADAPTIVE_LIGHTING = "switch.adaptive_lighting_basement_studio"
DOOR_TIMER = "timer.basement_studio_door_timer"
SCENE_SELECT = "input_select.basement_studio_scenes"

# Climate entities
BASEMENT_CLIMATE = "climate.basement_studio_vtherm"

# Lighting entities
BASEMENT_STUDIO_LIGHTS = "light.basement_studio_lights"
BASEMENT_STUDIO_INDIVIDUAL_LIGHTS = ["light.basement_led_strip_1", "light.basement_tall_lamp", "light.basement_short_lamp", "light.basement_stairwell"]

# Helper functions
def turn_off_modes():
    """Turn off all studio modes by iterating through the `ALL_MODES` list and turning each one off."""
    for mode in ALL_MODES:
        log.debug(f"Turning off mode: {mode}")
        input_boolean.turn_off(entity_id=mode)

def timer_logic(logic: str, entity_id: str = DOOR_TIMER):
    """Start or cancel the basement studio door timer.

    Args:
        logic (str): Either `start` to start the timer or `cancel` to cancel it.
        entity_id (str): The entity ID of the timer to control. Defaults to `DOOR_TIMER`.
    """
    if logic == "start":
        duration = timer_duration("input_number.basement_studio_lights_off_delay")
        if duration is None:
            duration = 600
        log.info(f"Starting basement studio door timer for duration={duration}s.")
        timer.start(entity_id=entity_id, duration=duration)
    if logic == "cancel":
        log.info("Cancelling basement studio door timer.")
        timer.cancel(entity_id=entity_id)

def control_basement_heater(entity_id: str = BASEMENT_CLIMATE, hvac_mode: str = "heat", preset_mode: str | None = None):
    """Control the basement heater by setting the HVAC mode and optionally the preset mode.

    Args:
        entity_id (str): The entity ID of the basement climate control. Defaults to `BASEMENT_CLIMATE`.
        hvac_mode (str): The HVAC mode to set. Defaults to `heat`.
        preset_mode (str | None): The preset mode to set. If `None`, no preset mode is applied.
    """
    log.debug(f"Controlling basement heater with entity_id={entity_id}, hvac_mode={hvac_mode}, preset_mode={preset_mode}")
    climate.set_hvac_mode(entity_id=entity_id, hvac_mode=hvac_mode)
    task.sleep(3)
    if preset_mode:
        log.debug(f"Setting basement heater preset mode to {preset_mode}")
        climate.set_preset_mode(entity_id=entity_id, preset_mode=preset_mode)
    else:
        log.debug("No preset mode specified for basement heater.")

def heater_logic(logic: str):
    """Execute heater logic based on the provided logic argument.

    Args:
        logic (str): The logic to execute. Can be `startup` or `shutdown`.
    """
    if state.get(HEATER_ALLOWED) == 'on':
        log.debug(f"Heater logic invoked with logic={logic}")
        if logic == "startup":
            low_forecasted_high_temp = 55
            low_outdoor_temp = 40
            low_basement_temp = 64
            today_high_temp = get_temp(TODAY_HIGH_TEMP)
            outdoor_temp = get_temp(OUTDOOR_TEMP)
            basement_temp = get_temp(BASEMENT_TEMP)
            hvac_mode = "heat"
            preset_mode = "activity"
            if today_high_temp is None or today_high_temp < low_forecasted_high_temp:
                log.info("Basement heater turned on due to occupancy and low forecasted high temperature.")
            elif outdoor_temp is None or outdoor_temp < low_outdoor_temp:
                log.info("Basement heater turned on due to occupancy and low current outdoor temperature.")
            elif basement_temp is None or basement_temp < low_basement_temp:
                log.info("Basement heater turned on due to occupancy and low basement temperature.")
            else:
                hvac_mode = "off"
                preset_mode = None
                log.info("Basement heater left off due to sufficient temperatures.")
            control_basement_heater(hvac_mode=hvac_mode, preset_mode=preset_mode)
        elif logic == "shutdown":
            outdoor_temp_threshold = 32
            outdoor_temp = get_temp(OUTDOOR_TEMP)
            if outdoor_temp is not None and outdoor_temp > outdoor_temp_threshold:
                control_basement_heater(hvac_mode="off")
                log.info("Basement heater deactivated.")
            else:
                if state.get(NIGHT_MODE) == 'on':
                    preset = "frost"
                else:
                    preset = "activity"
                control_basement_heater(hvac_mode="heat", preset_mode=preset)
                log.info(f"Basement heater activated with preset mode: {preset}.")

def door_wait():
    """Wait for the basement door to open and close, turning off devices and canceling the door timer as needed."""
    log.info("Waiting for basement door to open.")
    door_open = task.wait_until(
        state_trigger = f"{BASEMENT_DOOR} == 'on'",
        timeout = 300 # Wait up to 5 minutes for the basement door to open
    )
    if door_open["trigger_type"] == "timeout":
        log.info("Basement door did not open within the timeout period.")
    else:
        log.info("Basement door opened.")

    if state.get("fan.basement_fan") == "on":
        fan.turn_off(entity_id="fan.basement_fan")
        log.info("Basement fan turned off.")
    light.turn_off(entity_id=BASEMENT_STUDIO_LIGHTS)
    log.info("Basement studio lights turned off.")

    log.info("Waiting for basement door to close.")
    door_close = task.wait_until(
        state_trigger = f"{BASEMENT_DOOR} == 'off'",
        timeout = 60 # Wait up to 1 minute for the basement door to close
    )
    if door_close["trigger_type"] == "timeout":
        log.info("Basement door did not close within the timeout period.")
    else:
        log.info("Basement door closed.")
    task.sleep(1)

    timer.cancel(entity_id="timer.basement_studio_door_timer")
    log.info("Basement studio door timer canceled.")

def devices_on(hass_user: str | None = None):
    """Turn on basement devices and optionally notify the user to turn on Kallen's computer.

    Args:
        hass_user (str | None): The Home Assistant user to notify if Kallen's computer is off. Defaults to `None`.
    """
    script.tony_desktop_wake()
    log.info("Tony's desktop wake script called.")
    media_player.turn_on(entity_id="media_player.basement_tv")
    log.info("Basement TV turned on.")
    if state.get("binary_sensor.kallen_desktop_on") == "off" and hass_user:
        title = "Basement On"
        message = "Should I turn on Kallen's computer?"
        tag = "kallen_PC"
        who = hass_user
        type = "alert"
        actions = [
            {
                "action": "KALLEN_PC_YES",
                "title": "Yes",
                "icon": "mdi:thumb-up"
            },
            {
                "action": "KALLEN_PC_NO",
                "title": "No",
                "icon": "mdi:thumb-down"
            }
        ]
        script.text_notify(title=title, message=message, tag=tag, who=who, type=type, actions=actions) # pyright: ignore[reportArgumentType]
        log.info("Kallen's computer startup notification sent.")

def devices_off():
    """Turn off basement devices and handle shutdown or lock notifications for Kallen's and Tony's desktops."""
    if state.get("media_player.basement_tv") != "playing":
        media_player.turn_off(entity_id="media_player.basement_tv")
        log.info("Basement TV turned off.")
    if state.get("binary_sensor.kallen_desktop_on") == "on":
        if state.get("input_boolean.kallen_computer_updates") == "off":
            script.kallen_desktop_shutdown()
            log.info("Kallen's desktop shutdown.")
        else:
            script.kallen_desktop_lock()
            input_boolean.turn_off(entity_id="input_boolean.kallen_computer_updates")
            log.info("Kallen's desktop locked due to being flagged for updates.")
    if state.get("binary_sensor.tony_desktop_on") == "on":
        script.text_notify(
            type = "alert",
            who = "tony",
            title = "Basement Shutting Down",
            message = "Would you like to shut down your computer?",
            tag = "tony-pc-shutdown",
            actions = [
                {
                    "action": "TONY_COMPUTER_SHUTDOWN",
                    "title": "Shutdown"
                },
                {
                    "action": "TONY_COMPUTER_LOCK",
                    "title": "Lock"
                },
                {
                    "action": "TONY_COMPUTER_IGNORE",
                    "title": "Do Nothing"
                }
            ]
        )
        log.info("Tony's desktop shutdown notification sent.")

def recliner_mode(mode: str):
    """Activate or deactivate recliner mode in the basement studio.

    Args:
        mode (str): Either `on` to activate recliner mode or `off` to deactivate it.
    """
    task.unique("recliner_mode")
    if mode == "on":
        log.info("Recliner mode turned on.")
        input_select.select_option(
            entity_id=SCENE_SELECT,
            option="Stairwell"
        )
        input_boolean.turn_on(
            entity_id=[
                "input_boolean.white_noise_basement",
                STUDIO_QUIET
            ]
        )
        log.info("White noise and studio quiet mode activated.")
    elif mode == "off":
        log.info("Recliner mode turned off.")
        light.turn_off(entity_id=BASEMENT_STUDIO_LIGHTS)
        task.sleep(1)
        switch.turn_on(entity_id=ADAPTIVE_LIGHTING)
        task.sleep(1)
        brightness, fade_delay = get_adaptive_fade(adaptive_switch=ADAPTIVE_LIGHTING)
        input_boolean.turn_off(entity_id=STUDIO_QUIET)
        log.info(f"Applying adaptive fade with brightness={brightness} and fade_delay={fade_delay}.")
        light.turn_on(
            entity_id=BASEMENT_STUDIO_LIGHTS,
            brightness_pct=brightness,
            transition=fade_delay
        )
        end_fade = task.wait_until(
            state_trigger=[
                "input_select.basement_studio_scenes == 'Adaptive'",
                f"{BASEMENT_STUDIO_LIGHTS} == 'off'",
                "binary_sensor.tony_desktop_idle == 'off' and binary_sensor.tony_desktop_idle.old == 'on'"
            ],
            state_check_now=False,
            timeout=fade_delay or 300
        )

        trigger_map = {
            SCENE_SELECT: "adaptive",
            BASEMENT_STUDIO_LIGHTS: "lights-off",
            "binary_sensor.tony_desktop_idle": "computer",
        }

        trigger_id = "none"
        if end_fade.get("trigger_type") == "state":
            trigger_id = trigger_map.get(end_fade["var_name"], "none")

        if trigger_id == "adaptive":
            log.info(f"Fade ended due to state change: {trigger_id}")
            adaptive_lighting.set_manual_control(
                entity_id=ADAPTIVE_LIGHTING,
                manual_control=False
            )
        elif trigger_id == "lights-off":
            log.info("Fade ended due to lights being turned off.")
            input_text.set_value(
                entity_id="input_text.basement_studio_selected_scene",
                value="Adaptive"
            )
            adaptive_lighting.set_manual_control(
                entity_id=ADAPTIVE_LIGHTING,
                manual_control=False
            )
        else:
            log.info("Fade ended due to timeout or computer trigger")
            input_select.select_option(
                entity_id=SCENE_SELECT,
                option="Adaptive"
            )
            adaptive_lighting.set_manual_control(
                entity_id=ADAPTIVE_LIGHTING,
                manual_control=False
            )

        input_boolean.turn_off(entity_id="input_boolean.white_noise_basement")

def do_not_disturb(mode: str):
    """Activate the do not disturb mode for the basement.

    Args:
        mode (str): The mode to set for do not disturb. Can be `on` or `off`.
    """
    log.info(f"Setting Do Not Disturb mode to '{mode}' for the basement studio.")
    topic = "house/studio/dnd"
    mqtt.publish(topic=topic, payload=mode, retain=True)
    log.info(f"Published Do Not Disturb mode '{mode}' to MQTT topic '{topic}'")
    if mode == "on":
        adaptive_lighting.set_manual_control(
            entity_id=ADAPTIVE_LIGHTING,
            lights=["light.basement_stairwell"],
            manual_control=True,
        )
        log.info("Adaptive lighting set to manual control for basement stairwell")
        light.turn_on(entity_id="light.basement_stairwell", brightness_pct=100, rgb_color=(255,0,0))
        log.info("Basement stairwell light set to red for Do Not Disturb mode.")
    elif mode == "off":
        selected_scene = state.get("input_text.basement_studio_selected_scene")
        log.info(f"Recording selected scene for basement studio: {selected_scene}")
        adaptive_lighting.set_manual_control(
            entity_id=ADAPTIVE_LIGHTING,
            lights=["light.basement_stairwell"],
            manual_control=False,
        )
        log.info("Adaptive lighting manual control released for basement stairwell.")
        if state.get(OCCUPIED) == "on":
            adaptive_lighting.apply(
                entity_id=ADAPTIVE_LIGHTING,
                lights=["light.basement_stairwell"],
                adapt_brightness=True,
                adapt_color=True,
            )
            log.info("Adaptive lighting applied for basement stairwell.")
            if selected_scene != "Adaptive":
                input_select.select_option(
                    entity_id=SCENE_SELECT,
                    option=selected_scene
                )
                log.info(f"Scene was not adaptive when DND was activated, restoring to '{selected_scene}'")
        else:
            light.turn_off(entity_id="light.basement_studio_lights")
            log.info("Basement studio not occupied, turning off lights.")

def light_alerts(trigger: str):
    """Handle light alerts based on the trigger type.

    Note:
        The `doorbell` trigger is not handled in this function, as it is currently in the `doorbell.py` module.

    Args:
        trigger (str): The type of trigger that caused the light alert. Options include:
            - `front_door_opened`: Triggered when the front door is opened.
    """
    backup_scenes("basement_restore", BASEMENT_STUDIO_INDIVIDUAL_LIGHTS)
    if trigger == "front_door_opened":
        log.info("Front door opened trigger received for basement light alerts.")
        duration = 5
        try:
            script.turn_on(
                entity_id="script.basement_lights_alert",
                variables={"duration": duration, "type": "red"} # pyright: ignore[reportCallIssue]
            )
        except Exception as e:
            log.error(f"Failed to trigger basement lights alert: {e}")
        else:
            task.sleep(duration)
            log.info("Basement lights alert for front door completed.")

# Main Basement On function
def basement_on(reason: str, hass_user: str | None = None):
    """Activate the basement on protocol.

    Args:
        reason (str): The reason for activating the basement on protocol. Can be `manual` or `auto`.
        hass_user (str | None): The Home Assistant user who triggered the manual activation. Defaults to `None`.
    """
    heater_logic(logic="startup")
    if reason == "manual":
        devices_on(hass_user=hass_user)
        input_boolean.turn_off(entity_id="input_boolean.basement_briefing_ran")

def basement_shutdown(mode: str = "full"):
    """Execute the basement shutdown protocol.

    Args:
        mode (str): The shutdown mode. Can be `full` for a complete shutdown or other modes as defined. Defaults to `full`.
    """
    task.unique("basement_shutdown")
    turn_off_modes()
    heater_logic(logic="shutdown")
    devices_off()
    if mode == "full":
        door_wait()

# Basement On Triggers
@state_trigger(f"{OCCUPIED} == 'on'")
@state_active(f"{NIGHT_MODE} == 'off'")
def basement_occupied_on():
    """Trigger the basement on protocol when occupancy is detected and night mode is off."""
    log.info("Basement On protocol triggered due to occupancy.")
    basement_on(reason="auto")

def _basement_on_manual(context):
    """Handle manual activation of the basement on protocol.

    Args:
        context: The context of the service call, containing user information.
    """
    user_id = context.user_id
    hass_user_info = get_user_info(user_id=user_id)
    if hass_user_info:
        hass_user = hass_user_info.get("hass_user")
        log.info("Basement On Manual service called by user: {hass_user}")
    else:
        hass_user = None
        log.info("Basement On Manual service called by an automation or unknown user.")
    basement_on(reason="manual", hass_user=hass_user)

@state_trigger("input_button.basement_on")
def basement_on_button_pressed(context, value, old_value):
    """Handle the event when the basement on button is pressed.

    Args:
        context: The context of the service call, containing user information.
        value: The current value of the button.
        old_value: The previous value of the button.
    """
    if value not in ["unavailable", "unknown"] and old_value != "unavailable":
        _basement_on_manual(context)
    else:
        log.debug(f"Basement On button pressed with value={value}, old_value={old_value}")

@service()
def basement_on_manual(context):
    """yaml
name: Basement On Manual
description: Manually activate Basement On protocol
"""
    _basement_on_manual(context)

# Basement Shutdown Triggers
@state_trigger("input_button.basement_shutdown")
def basement_shutdown_button_pressed(value, old_value):
    """Handle the event when the basement shutdown button is pressed.

    Args:
        value: The current value of the button.
        old_value: The previous value of the button.
    """
    if value not in ["unavailable", "unknown"] and old_value != "unavailable":
        basement_shutdown()
    else:
        log.debug(f"Basement Shutdown button pressed with value={value}, old_value={old_value}")

@service()
def basement_shutdown_manual(mode: str = "full"):
    """yaml
name: Basement Shutdown Manual
description: Manually activate Basement Shutdown protocol
fields:
    mode:
        description: Full shutdown or abridged?
        example: full
        required: false
        selector:
            select:
                options:
                    - full
                    - abridged
"""
    log.info("Basement Shutdown Manual service called.")
    basement_shutdown(mode)

# Recliner Mode Triggers
@state_trigger(f"{RECLINER_MODE} == 'on' and {RECLINER_MODE}.old == 'off'")
def recliner_mode_on():
    """Handle the event when recliner mode is turned on."""
    recliner_mode(mode="on")

@state_trigger(f"{RECLINER_MODE} == 'off' and {RECLINER_MODE}.old == 'on'")
def recliner_mode_off():
    """Handle the event when recliner mode is turned off."""
    recliner_mode(mode="off")

# Lights Handling
@state_trigger(f"{BASEMENT_DOOR} == 'on' and {BASEMENT_DOOR}.old == 'off'")
@state_active(f"{LIGHTS_HANDLING} == 'on' and {STUDIO_QUIET} == 'off'")
def basement_studio_door_opened():
    """Handle the event when the basement studio door is opened."""
    log.info("Basement studio door opened.")
    if state.get(BASEMENT_STUDIO_LIGHTS) == "off":
        light.turn_on(entity_id=BASEMENT_STUDIO_LIGHTS)
    timer_logic("cancel")

@state_trigger(f"{BASEMENT_DOOR} == 'off' and {BASEMENT_DOOR}.old == 'on'")
@state_active(f"{LIGHTS_HANDLING} == 'on' and {STUDIO_QUIET} == 'off'")
def basement_studio_door_closed():
    """Handle the event when the basement studio door is closed."""
    log.info("Basement studio door closed.")
    if state.get(OCCUPIED) == "off":
        timer_logic("start")

@state_trigger([
    f"{OCCUPIED} == 'on' and {OCCUPIED}.old == 'off'",
    f"{RECLINER_MODE} == 'on' and {RECLINER_MODE}.old == 'off'",
    f"{STREAMING_STATUS} == 'streaming' and {STREAMING_STATUS}.old == 'offline'"
])
@state_active(f"{LIGHTS_HANDLING} == 'on' and {STUDIO_QUIET} == 'off'")
def basement_studio_door_timer_cancel():
    """Cancel the basement studio door timer."""
    timer_logic("cancel")

@state_trigger(f"{OCCUPIED} == 'off' and {OCCUPIED}.old == 'on'")
@state_active(f"{LIGHTS_HANDLING} == 'on' and {STUDIO_QUIET} == 'off'")
def basement_studio_door_timer_start():
    """Start the basement studio door timer if conditions are met."""
    if state.get(BASEMENT_STUDIO_LIGHTS) == "on" and state.get(DOOR_TIMER) == "idle":
        log.info("Basement unoccupied, starting door timer.")
        timer_logic("start")

@event_trigger("timer.finished", f"entity_id == '{DOOR_TIMER}'")
@state_active(f"{LIGHTS_HANDLING} == 'on' and {STUDIO_QUIET} == 'off'")
def basement_studio_door_timer_finished():
    """Handle the event when the basement studio door timer finishes."""
    log.info("Basement studio door timer finished.")
    if (state.get(BASEMENT_DOOR) == "off" and 
        state.get(OCCUPIED) == "off" and
        state.get(BASEMENT_STUDIO_LIGHTS) == "on"):
            light.turn_off(entity_id=BASEMENT_STUDIO_LIGHTS)

# Light Alerts Triggers
@state_trigger(f"{FRONT_DOOR} == 'on' and {FRONT_DOOR}.old == 'off'")
@state_active(f"{BASEMENT_STUDIO_LIGHTS} == 'on' and {STUDIO_QUIET} == 'off'")
def front_door_opened_alert():
    """Handle the event when the front door is opened and basement studio lights are on."""
    light_alerts(trigger="front_door_opened")

# Do Not Disturb Triggers
@state_trigger(f"{DO_NOT_DISTURB} == 'on' and {DO_NOT_DISTURB}.old == 'off'")
def do_not_disturb_activated():
    """Handle the event when Do Not Disturb is activated."""
    do_not_disturb(mode="on")

@state_trigger(f"{DO_NOT_DISTURB} == 'off' and {DO_NOT_DISTURB}.old == 'on'")
def do_not_disturb_deactivated():
    """Handle the event when Do Not Disturb is deactivated."""
    do_not_disturb(mode="off")

@state_trigger(f"{SCENE_SELECT} != 'Select' and {SCENE_SELECT}.old not in ['unknown', 'unavailable']")
def scene_change_dnd():
    """Set the stairwell light back to red if a scene is selected while Do Not Disturb is active."""
    if state.get(DO_NOT_DISTURB) == "on":
        log.info("Scene selected while Do Not Disturb is active.")
        task.sleep(2)
        log.info("Resetting stairwell light to red.")
        do_not_disturb(mode="on")