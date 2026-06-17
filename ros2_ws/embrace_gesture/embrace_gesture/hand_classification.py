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

"""ROS 2 lifecycle node for hand classification."""

import os
from datetime import datetime, timezone
import threading
from typing import List, Union

from ament_index_python.packages import get_package_share_directory

from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue

from embrace_gesture.orion_ld_reporting import GestureOrionReporter

from embrace_gesture_skill_msgs.msg import Hand2DArray, GestureLabelArray

from hri_msgs.msg import NormalizedPointOfInterest2D

import numpy as np

import onnxruntime as ort

from rcl_interfaces.msg import ParameterDescriptor

from rclpy.lifecycle import Node
from rclpy.lifecycle import State
from rclpy.lifecycle import TransitionCallbackReturn

from std_msgs.msg import Bool


class EmbraceHandClassification(Node):
    """Classification for the embrace gesture skill.

    This is a ROS2 lifecycle node that subscribes to hand landmarks, runs the
    ONNX classification model, and publishes labels.
    """

    def __init__(self):
        """Construct the node."""
        super().__init__('embrace_hand_classification')

        # Declare ROS parameters
        #
        # These can also be seen in config/00-defaults.yml
        self.declare_parameter(
            'detection_topic', '/skill/embrace_gesture/detections',
            ParameterDescriptor(description='The topic to subscribe to for the hand landmarks of type embrace_gesture_skill_msgs/Hand2DArray')
        )
        self.declare_parameter(
            'gesture_topic', '/skill/embrace_gesture/gesture',
            ParameterDescriptor(description='The topic to publish gesture class output of type embrace_gesture_skill_msgs/GestureLabelArray')
        )
        self.declare_parameter(
            'high_priority_topic', '/skill/embrace_gesture/priority',
            ParameterDescriptor(description='The topic to publish high-priority gesture output of type std_msgs/Bool')
        )
        self.declare_parameter(
            'compute_enable_topic', '/skill/embrace_gesture/compute_enable',
            ParameterDescriptor(description='The topic to subscribe to for enabling inference of type std_msgs/Bool')
        )
        self.declare_parameter(
            'gesture_model_name', 'priority.onnx',
            ParameterDescriptor(description='The name of the ONNX model to use for gesture classification')
        )
        self.declare_parameter(
            'high_priority_class', 'priority',
            ParameterDescriptor(description='The class label for the high-priority gesture')
        )
        self.declare_parameter(
            'use_orion_ld', False,
            ParameterDescriptor(description='Whether to use ORION-lD for FIWARE event reporting')
        )
        self.declare_parameter(
            'orion_ld_url', 'http://localhost:1026',
            ParameterDescriptor(description='ORION-LD base URL for FIWARE event reporting')
        )

        self.get_logger().info('Initialising...')
        self._timer = None
        self._diag_pub = None
        self._diag_timer = None
        self._landmarks_sub = None
        self._compute_enable_sub = None
        self._gesture_pub = None
        self._high_priority_pub = None

        self.model = None
        self.input_name = None
        self.input_shape = None
        self.input_dtype = None
        self.output_name = None
        self.output_shape = None

        self.processing_lock = threading.Lock()
        self.should_compute = False
        self._orion_reporter = None

        self.get_logger().info('embrace_hand_classification started, but not yet configured.')
    
    def _load_model(self, model_path: str) -> ort.InferenceSession:
        """Load an ONNX model."""
        try:
            return ort.InferenceSession(model_path)
        except Exception as exc:
            self.get_logger().error(f'ONNX Runtime failed to load {model_path}: {exc}')
            raise

    def _warmup_model(self, warmup_runs: int = 10) -> None:
        """Warm up the model with dummy inputs."""
        self.get_logger().info('Warming up model...')
        dummy_input = np.random.randn(*self.input_shape).astype(self.input_dtype)

        # Perform warmup runs
        for i in range(warmup_runs):
            try:
                _ = self.model.run([self.output_name], {self.input_name: dummy_input.astype(self.input_dtype)})
            except Exception as e:
                self.get_logger().warning(f'Warmup run {i+1} failed: {e}')

        self.get_logger().info(f'Model warmup completed ({warmup_runs} runs)')

    def compute_enable_callback(self, msg: Bool) -> None:
        """Enable or disable inference based on an external signal."""
        self.should_compute = msg.data

    def landmarks_callback(self, data: Hand2DArray) -> None:
        """Process an incoming hand array when computation is enabled."""
        # make sure we are allowed to compute
        if not self.should_compute:
            return
        
        # make sure we only run one at a time
        with self.processing_lock:
            # add classification labels to list and publish
            msg = GestureLabelArray(
                labels=[self.predict(hand.points) for hand in data.hands]
            )
            msg.header.stamp = data.header.stamp
            self._gesture_pub.publish(msg)

            # check for high-priority
            if self.get_parameter('high_priority_class').value in msg.labels:
                msg = Bool(
                    data=True
                )
                self._high_priority_pub.publish(msg)
                # publish to orion-ld
                if self._orion_reporter is not None:
                    stamp = data.header.stamp
                    event_time = datetime.fromtimestamp(
                        stamp.sec + stamp.nanosec * 1e-9,
                        tz=timezone.utc,
                    ).isoformat()
                    self._orion_reporter.report(
                        value=self.get_parameter('high_priority_class').value,
                        timestamp=event_time,
                    )

    def predict(self, points: List[NormalizedPointOfInterest2D]) -> str:
        """
        Classify the hand based on the landmarks.
        
        Args:
            points: List of NormalizedPointOfInterest2D messages
            
        Returns:
            label: a string label
        """
                
        # preprocessing
        points = self.preprocess(points)
        
        try:
            output = self.model.run([self.output_name], {self.input_name: points.astype(self.input_dtype)})[0]
            return str(output)
        except Exception as exc:
            self.get_logger().error(f'Error in predict: {exc}')
            return 'na'

    def preprocess(self, points: List[NormalizedPointOfInterest2D], base_scaling=0.25) -> np.ndarray:
        """Performs preprocessing steps on incoming landmarks by calculating distances.

        Args:
        points: List of NormalizedPointOfInterest2D messages
        base_scaling: a float object between 0.0 - 1.0

        Returns:
        A numpy array shaped for the ONNX model input (typically [1, 21, 2]).
        """
        
        # extract points
        points_array = []
        for landmark in points:
            points_array.append([landmark.x, landmark.y])
        points_array = np.array(points_array)

        return points_array[np.newaxis, :]

    #################################
    #
    # Lifecycle transitions callbacks
    #
    def on_configure(self, state: State) -> TransitionCallbackReturn:
        """
        Configure the model handler.

        While configured but not activated, the node should not perform
        inference beyond what is required for setup.

        :return: The state machine either invokes a transition to the
            'inactive' state or stays in 'unconfigured' depending on the
            return value.
            TransitionCallbackReturn.SUCCESS transitions to 'inactive'.
            TransitionCallbackReturn.FAILURE transitions to 'unconfigured'.
            TransitionCallbackReturn.ERROR or any uncaught exceptions to
            'errorprocessing'
        """
        if self.get_parameter('use_orion_ld').value:
            self._orion_reporter = GestureOrionReporter(self)
            self._orion_reporter.start(
                orion_ld_url=self.get_parameter('orion_ld_url').value
            )
        
        # configure and start diagnostics publishing
        self._diag_pub = self.create_publisher(DiagnosticArray, '/diagnostics', 1)
        self._diag_timer = self.create_timer(1., self.publish_diagnostics)

        self._landmarks_sub = self.create_subscription(
            Hand2DArray,
            self.get_parameter('detection_topic').value,
            self.landmarks_callback,
            10
        )
        self._compute_enable_sub = self.create_subscription(
            Bool,
            self.get_parameter('compute_enable_topic').value,
            self.compute_enable_callback,
            10
        )

        self._gesture_pub = self.create_publisher(
            GestureLabelArray,
            self.get_parameter('gesture_topic').value,
            1
        )
        self._high_priority_pub = self.create_publisher(
            Bool,
            self.get_parameter('high_priority_topic').value,
            1
        )

        try:
            pkg_share = get_package_share_directory('embrace_gesture')
            model_path = os.path.join(
                pkg_share,
                'models',
                self.get_parameter('gesture_model_name').value,
            )
            self.get_logger().info(f'Loading model from: {model_path}')

            self.model = self._load_model(model_path)
            # input details
            # TODO: you should modify this to account for your own model
            self.input_name = 'input'
            self.input_shape = (1, 21, 2)
            self.input_dtype = np.float32
            # output details - assumes single output
            output_details = self.model.get_outputs()[0]
            self.output_name = output_details.name
            self.output_shape = output_details.shape
            self._warmup_model()
        except Exception as exc:
            self.get_logger().error(
                f'hand_classification configure failed: {exc}',
                exc_info=True,
            )
            return TransitionCallbackReturn.FAILURE

        self.get_logger().info('embrace_hand_classification is configured, but not yet active')
        return TransitionCallbackReturn.SUCCESS

    def on_activate(self, state: State) -> TransitionCallbackReturn:
        """Activate the model handler."""
        self.get_logger().info('embrace_hand_classification is active and running')
        return super().on_activate(state)

    def on_deactivate(self, state: State) -> TransitionCallbackReturn:
        """Deactivate the model handler."""
        self.should_compute = False
        self.get_logger().info('embrace_hand_classification is stopped (inactive)')
        return super().on_deactivate(state)

    def on_shutdown(self, state: State) -> TransitionCallbackReturn:
        """
        Shutdown the node, after a shutting-down transition is requested.

        :return: The state machine either invokes a transition to the
            'finalized' state or stays in the current state depending on the
            return value.
            TransitionCallbackReturn.SUCCESS transitions to 'finalized'.
            TransitionCallbackReturn.FAILURE remains in current state.
            TransitionCallbackReturn.ERROR or any uncaught exceptions to
            'errorprocessing'
        """
        self.get_logger().info('Shutting down embrace_gesture model handler.')

        self.destroy_timer(self._diag_timer)
        self.destroy_publisher(self._diag_pub)
        self.destroy_publisher(self._gesture_pub)

        self.get_logger().info('embrace_hand_classification finalized.')
        return TransitionCallbackReturn.SUCCESS

    #################################

    def publish_diagnostics(self):
        """Publish the current diagnostic status."""
        arr = DiagnosticArray()
        msg = DiagnosticStatus(
            level=DiagnosticStatus.OK,
            name='/skill/embrace_gesture/embrace_hand_classification',
            message='embrace_gesture model handler is running',
            values=[
                KeyValue(key='Module name', value='embrace_gesture'),
                KeyValue(key='Current lifecycle state',
                         value=self._state_machine.current_state[1]),
                KeyValue(key='Compute enabled', value=str(self.should_compute)),
            ],
        )

        arr.header.stamp = self.get_clock().now().to_msg()
        arr.status = [msg]
        self._diag_pub.publish(arr)
