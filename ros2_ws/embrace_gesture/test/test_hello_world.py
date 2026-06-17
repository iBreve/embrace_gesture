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

"""Smoke tests for embrace_gesture and embrace_gesture_skill_msgs integration."""

import os

from ament_index_python.packages import get_package_share_directory

from embrace_gesture import hand_classification, hand_detection, skill_impl
from embrace_gesture_skill_msgs.action import EmbraceGesture
from embrace_gesture_skill_msgs.msg import GestureLabelArray, Hand2D, Hand2DArray


def test_skill_msgs_import_and_fields():
    assert Hand2D.WRIST == 0
    assert Hand2D.PINKY_TIP == 20
    assert len(Hand2D().points) == 21

    labels = GestureLabelArray(labels=['priority', 'other'])
    assert labels.labels == ['priority', 'other']

    hands = Hand2DArray()
    assert hands.hands == []


def test_action_type_is_available():
    goal = EmbraceGesture.Goal()
    goal.class_to_look_for = 'priority'
    goal.duration_seconds = 1.0
    goal.class_appearance_percentage = 0.5
    assert goal.class_to_look_for == 'priority'


def test_package_share_contains_defaults_and_model():
    share_dir = get_package_share_directory('embrace_gesture')
    assert os.path.isfile(os.path.join(share_dir, 'config', '00-defaults.yml'))
    assert os.path.isfile(os.path.join(share_dir, 'models', 'priority.onnx'))


def test_skill_modules_are_importable():
    assert skill_impl.EmbraceGestureSkillImpl.__name__ == 'EmbraceGestureSkillImpl'
    assert hand_detection.EmbraceHandDetection.__name__ == 'EmbraceHandDetection'
    assert hand_classification.EmbraceHandClassification.__name__ == 'EmbraceHandClassification'
