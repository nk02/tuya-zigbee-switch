import pytest

from tests.conftest import Device, RelayButtonPair
from tests.zcl_consts import (
    ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_SCENE_COUNT,
    ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_SCENE_GROUP_ID,
    ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_SCENE_ID,
    ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_SCENE_MODE,
    ZCL_CLUSTER_LEVEL_CONTROL,
    ZCL_CLUSTER_ON_OFF,
    ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG,
    ZCL_CLUSTER_SCENES,
    ZCL_CMD_LEVEL_MOVE_WITH_ON_OFF,
    ZCL_CMD_LEVEL_STOP_WITH_ON_OFF,
    ZCL_CMD_ONOFF_OFF,
    ZCL_CMD_SCENES_RECALL_SCENE,
    ZCL_ONOFF_CONFIGURATION_BINDED_MODE_SHORT,
    ZCL_ONOFF_CONFIGURATION_RELAY_MODE_DETACHED,
    ZCL_ONOFF_CONFIGURATION_SCENE_MODE_CLICK_CYCLE,
    ZCL_ONOFF_CONFIGURATION_SCENE_MODE_ON_SCENE,
    ZCL_ONOFF_CONFIGURATION_SCENE_MODE_ON_SCENE_LONG_CYCLE,
    ZCL_ONOFF_CONFIGURATION_SWITCH_ACTION_TOGGLE_SMART_SYNC,
    ZCL_ONOFF_CONFIGURATION_SWITCH_TYPE_MOMENTARY,
)


def _setup_detached_momentary_scene(
    device: Device,
    pair: RelayButtonPair,
    scene_mode: int,
    group_id: int,
    scene_id: int,
    scene_count: int,
):
    device.zcl_switch_mode_set(
        pair.switch_endpoint, ZCL_ONOFF_CONFIGURATION_SWITCH_TYPE_MOMENTARY
    )
    device.zcl_switch_relay_mode_set(
        pair.switch_endpoint, ZCL_ONOFF_CONFIGURATION_RELAY_MODE_DETACHED
    )
    device.zcl_switch_binding_mode_set(
        pair.switch_endpoint, ZCL_ONOFF_CONFIGURATION_BINDED_MODE_SHORT
    )
    device.zcl_switch_actions_set(
        pair.switch_endpoint, ZCL_ONOFF_CONFIGURATION_SWITCH_ACTION_TOGGLE_SMART_SYNC
    )
    device.write_zigbee_attr(
        pair.switch_endpoint,
        ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG,
        ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_SCENE_MODE,
        scene_mode,
    )
    device.write_zigbee_attr(
        pair.switch_endpoint,
        ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG,
        ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_SCENE_GROUP_ID,
        group_id,
    )
    device.write_zigbee_attr(
        pair.switch_endpoint,
        ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG,
        ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_SCENE_ID,
        scene_id,
    )
    device.write_zigbee_attr(
        pair.switch_endpoint,
        ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG,
        ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_SCENE_COUNT,
        scene_count,
    )
    device.zcl_relay_on(pair.relay_endpoint)
    device.set_network(1)


def _expected_recall_payload(group_id: int, scene_id: int) -> bytes:
    return group_id.to_bytes(2, "little") + bytes([scene_id])


def test_scene_mode_on_scene_recalls_scene_and_keeps_dimming(
    device: Device, relay_button_pair: RelayButtonPair
):
    group_id = 0x1234
    _setup_detached_momentary_scene(
        device,
        relay_button_pair,
        ZCL_ONOFF_CONFIGURATION_SCENE_MODE_ON_SCENE,
        group_id=group_id,
        scene_id=1,
        scene_count=1,
    )

    # First click -> Recall Scene(group_id, 1)
    device.clear_events()
    device.click_button(relay_button_pair.button_pin)
    evt = device.wait_for_cmd_send(
        relay_button_pair.switch_endpoint,
        ZCL_CLUSTER_SCENES,
        ZCL_CMD_SCENES_RECALL_SCENE,
    )
    assert evt.data == _expected_recall_payload(group_id, 1)
    assert device.zcl_relay_get(relay_button_pair.relay_endpoint) == "1"

    # Second click -> normal OnOff OFF
    device.clear_events()
    device.click_button(relay_button_pair.button_pin)
    device.wait_for_cmd_send(
        relay_button_pair.switch_endpoint, ZCL_CLUSTER_ON_OFF, ZCL_CMD_ONOFF_OFF
    )
    assert device.zcl_relay_get(relay_button_pair.relay_endpoint) == "1"

    # Long press still sends dimming level move + stop on release
    device.clear_events()
    device.press_button(relay_button_pair.button_pin)
    device.step_time(2_000)
    device.wait_for_cmd_send(
        relay_button_pair.switch_endpoint,
        ZCL_CLUSTER_LEVEL_CONTROL,
        ZCL_CMD_LEVEL_MOVE_WITH_ON_OFF,
    )
    device.release_button(relay_button_pair.button_pin)
    device.wait_for_cmd_send(
        relay_button_pair.switch_endpoint,
        ZCL_CLUSTER_LEVEL_CONTROL,
        ZCL_CMD_LEVEL_STOP_WITH_ON_OFF,
    )


def test_scene_mode_on_scene_long_cycle(
    device: Device, relay_button_pair: RelayButtonPair
):
    group_id = 0x0007
    _setup_detached_momentary_scene(
        device,
        relay_button_pair,
        ZCL_ONOFF_CONFIGURATION_SCENE_MODE_ON_SCENE_LONG_CYCLE,
        group_id=group_id,
        scene_id=1,
        scene_count=3,
    )

    # Click 1 -> Recall Scene 1
    device.clear_events()
    device.click_button(relay_button_pair.button_pin)
    evt = device.wait_for_cmd_send(
        relay_button_pair.switch_endpoint,
        ZCL_CLUSTER_SCENES,
        ZCL_CMD_SCENES_RECALL_SCENE,
    )
    assert evt.data == _expected_recall_payload(group_id, 1)

    # Long press 1 -> Recall Scene 2 (no level move/stop)
    device.clear_events()
    device.long_click_button(relay_button_pair.button_pin)
    evt = device.wait_for_cmd_send(
        relay_button_pair.switch_endpoint,
        ZCL_CLUSTER_SCENES,
        ZCL_CMD_SCENES_RECALL_SCENE,
    )
    assert evt.data == _expected_recall_payload(group_id, 2)
    level_cmds = [
        c for c in device.zcl_list_cmds() if c.cluster == ZCL_CLUSTER_LEVEL_CONTROL
    ]
    assert len(level_cmds) == 0

    # Long press 2 -> Recall Scene 3
    device.clear_events()
    device.long_click_button(relay_button_pair.button_pin)
    evt = device.wait_for_cmd_send(
        relay_button_pair.switch_endpoint,
        ZCL_CLUSTER_SCENES,
        ZCL_CMD_SCENES_RECALL_SCENE,
    )
    assert evt.data == _expected_recall_payload(group_id, 3)

    # Short click -> turns OFF and resets cycle back to Scene 1
    device.clear_events()
    device.click_button(relay_button_pair.button_pin)
    device.wait_for_cmd_send(
        relay_button_pair.switch_endpoint, ZCL_CLUSTER_ON_OFF, ZCL_CMD_ONOFF_OFF
    )

    # Next short click -> Recall Scene 1 again
    device.clear_events()
    device.click_button(relay_button_pair.button_pin)
    evt = device.wait_for_cmd_send(
        relay_button_pair.switch_endpoint,
        ZCL_CLUSTER_SCENES,
        ZCL_CMD_SCENES_RECALL_SCENE,
    )
    assert evt.data == _expected_recall_payload(group_id, 1)


def test_scene_mode_click_cycle_and_zero_count_clamp(
    device: Device, relay_button_pair: RelayButtonPair
):
    group_id = 0x0002
    _setup_detached_momentary_scene(
        device,
        relay_button_pair,
        ZCL_ONOFF_CONFIGURATION_SCENE_MODE_CLICK_CYCLE,
        group_id=group_id,
        scene_id=5,
        scene_count=3,
    )

    for expected_scene in (5, 6, 7, 5):
        device.clear_events()
        device.click_button(relay_button_pair.button_pin)
        evt = device.wait_for_cmd_send(
            relay_button_pair.switch_endpoint,
            ZCL_CLUSTER_SCENES,
            ZCL_CMD_SCENES_RECALL_SCENE,
        )
        assert evt.data == _expected_recall_payload(group_id, expected_scene)

    # Writing scene_count = 0 must clamp safely to 1 (no division by zero)
    device.write_zigbee_attr(
        relay_button_pair.switch_endpoint,
        ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG,
        ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_SCENE_COUNT,
        0,
    )
    assert (
        int(
            device.read_zigbee_attr(
                relay_button_pair.switch_endpoint,
                ZCL_CLUSTER_ON_OFF_SWITCH_CONFIG,
                ZCL_ATTR_ONOFF_CONFIGURATION_SWITCH_SCENE_COUNT,
            )
        )
        == 1
    )
    device.clear_events()
    device.click_button(relay_button_pair.button_pin)
    evt = device.wait_for_cmd_send(
        relay_button_pair.switch_endpoint,
        ZCL_CLUSTER_SCENES,
        ZCL_CMD_SCENES_RECALL_SCENE,
    )
    assert evt.data == _expected_recall_payload(group_id, 5)
