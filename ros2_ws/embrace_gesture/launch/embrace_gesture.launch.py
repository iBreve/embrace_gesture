# Copyright (c) 2026 iBreve Ltd. All rights reserved.
# Lead development: [Seán O'Riordan] (https://github.com/seanie5011)
#
# Licensed under the Apache License, Version 2.0 (the 'License');
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an 'AS IS' BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from launch import LaunchDescription
from launch.actions import EmitEvent, RegisterEventHandler
from launch.events import matches_action
from launch_ros.actions import LifecycleNode
from launch_ros.events.lifecycle import ChangeState
from launch_ros.event_handlers import OnStateTransition
from lifecycle_msgs.msg import Transition
from launch_pal import get_pal_configuration


def _add_lifecycle_startup(ld: LaunchDescription, node: LifecycleNode) -> None:
    """Configure and activate a lifecycle node at startup."""
    configure_event = EmitEvent(event=ChangeState(
        lifecycle_node_matcher=matches_action(node),
        transition_id=Transition.TRANSITION_CONFIGURE))

    ld.add_action(configure_event)

    activate_event = RegisterEventHandler(OnStateTransition(
        target_lifecycle_node=node, goal_state='inactive',
        entities=[EmitEvent(event=ChangeState(
            lifecycle_node_matcher=matches_action(node),
            transition_id=Transition.TRANSITION_ACTIVATE))],
        handle_once=True))

    ld.add_action(activate_event)


def generate_launch_description():
    pkg = 'embrace_gesture'
    ld = LaunchDescription()

    # automatically fetch the start parameters for this node,
    # using defaults installed with the skill, as well as possible
    # user overrides
    skill_config = get_pal_configuration(pkg=pkg, node='embrace_gesture', ld=ld)
    hand_detection_config = get_pal_configuration(pkg=pkg, node='hand_detection', ld=ld)
    hand_classification_config = get_pal_configuration(pkg=pkg, node='hand_classification', ld=ld)

    skill_node = LifecycleNode(
        package=pkg,
        executable='start_skill',
        namespace='',
        name='embrace_gesture',
        parameters=skill_config["parameters"],
        remappings=skill_config["remappings"],
        arguments=skill_config["arguments"],
        output='both', emulate_tty=True,
    )

    hand_detection_node = LifecycleNode(
        package=pkg,
        executable='start_hand_detection',
        namespace='',
        name='hand_detection',
        parameters=hand_detection_config["parameters"],
        remappings=hand_detection_config["remappings"],
        arguments=hand_detection_config["arguments"],
        output='both', emulate_tty=True,
    )

    hand_classification_node = LifecycleNode(
        package=pkg,
        executable='start_hand_classification',
        namespace='',
        name='hand_classification',
        parameters=hand_classification_config["parameters"],
        remappings=hand_classification_config["remappings"],
        arguments=hand_classification_config["arguments"],
        output='both', emulate_tty=True,
    )

    ld.add_action(skill_node)
    ld.add_action(hand_detection_node)
    ld.add_action(hand_classification_node)

    # automatically perform the lifecycle transitions to configure and activate
    # the skill at startup
    _add_lifecycle_startup(ld, skill_node)
    _add_lifecycle_startup(ld, hand_detection_node)
    _add_lifecycle_startup(ld, hand_classification_node)

    return ld
