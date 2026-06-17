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

"""ROS 2 lifecycle node for hand detection."""

import threading

import cv2

from cv_bridge import CvBridge

from diagnostic_msgs.msg import DiagnosticArray, DiagnosticStatus, KeyValue

from embrace_gesture_skill_msgs.msg import Hand2D, Hand2DArray

from hri_msgs.msg import NormalizedPointOfInterest2D

import numpy as np

import mediapipe as mp

from rcl_interfaces.msg import ParameterDescriptor

from rclpy.lifecycle import Node
from rclpy.lifecycle import State
from rclpy.lifecycle import TransitionCallbackReturn

from sensor_msgs.msg import Image

from std_msgs.msg import Bool, Header


mp_hands = mp.solutions.hands

def _make_hand_2d_msg(
        header: Header,
        hand: dict
    ) -> Hand2D:
    """
    Transforms 2D hand landmarks to Hand2D message.

    Args:
        header: Header for the Hand2D message.
        hand: A dictionary containing the landmarks and handedness score for a hand.
            The order of the 21 hand landmarks follows MediaPipe hand landmark model.
            'landmarks': A list of tuples, each containing the x and y coordinates of a hand landmark.
            'score': A float containing the handedness score.

    Returns:
        A Hand2D message.
    """
    hand_msg = Hand2D()
    hand_msg.header = header

    # MediaPipe hand landmarks have 21 points
    for idx, (x, y) in enumerate(hand['landmarks']):
        point = NormalizedPointOfInterest2D()
        point.x = float(x)
        point.y = float(y)
        point.c = float(hand['score'])  # Using score as confidence score
        hand_msg.points[idx] = point

    return hand_msg

class EmbraceHandDetection(Node):
    """Detection for the embrace gesture skill.

    This is a ROS2 lifecycle node that subscribes to camera images, runs the
    mediapipe hand detection model, and publishes hand keypoints.
    """

    def __init__(self) -> None:
        """Construct the node."""
        super().__init__('embrace_hand_detection')

        # Declare ROS parameters
        #
        # These can also be seen in config/00-defaults.yml
        self.declare_parameter(
            'camera_topic', '/camera/image_raw',
            ParameterDescriptor(description='The topic to subscribe to for the camera image of type sensor_msgs/Image')
        )
        self.declare_parameter(
            'detection_topic', '/skill/embrace_gesture/detections',
            ParameterDescriptor(description='The topic to publish hand detection output of type embrace_gesture_skill_msgs/Hand2DArray')
        )
        self.declare_parameter(
            'compute_enable_topic', '/skill/embrace_gesture/compute_enable',
            ParameterDescriptor(description='The topic to subscribe to for enabling inference of type std_msgs/Bool')
        )
        self.declare_parameter(
            'max_num_hands', 2,
            ParameterDescriptor(description='Int describing maximum number of hands per frame for the mediapipe configuration')
        )
        self.declare_parameter(
            'min_detection_confidence', 0.5,
            ParameterDescriptor(description='Float describing minimum detection confidence for the mediapipe configuration')
        )
        self.declare_parameter(
            'min_tracking_confidence', 0.5,
            ParameterDescriptor(description='Float describing minimum tracking confidence for the mediapipe configuration')
        )

        self.get_logger().info('Initialising...')
        self._timer = None
        self._diag_pub = None
        self._diag_timer = None
        self._image_sub = None
        self._compute_enable_sub = None
        self._detection_pub = None

        self.detector = None

        self.processing_lock = threading.Lock()
        self.should_compute = False
        self.br = CvBridge()

        self.get_logger().info("embrace_hand_detection started, but not yet configured.")
    
    def compute_enable_callback(self, msg: Bool) -> None:
        """Enable or disable inference based on an external signal."""
        self.should_compute = msg.data

    def image_callback(self, data: Image) -> None:
        """Process an incoming camera image when computation is enabled."""
        # make sure we are allowed to compute
        if not self.should_compute:
            return
        
        # make sure we only run one at a time
        with self.processing_lock:
            # get current frame as cv2 / numpy array
            header = data.header
            current_frame = self.br.imgmsg_to_cv2(data, desired_encoding='bgr8')
            
            # detection
            input_image = self.preprocess(current_frame)
            hands = self.detect(input_image)

            # publish hand landmarks
            hand_array_msg = Hand2DArray()
            hand_array_msg.header = header
            for hand in hands:
                hand_msg = _make_hand_2d_msg(header, hand)
                hand_array_msg.hands.append(hand_msg)
            self._detection_pub.publish(hand_array_msg)

    def detect(self, input_image: np.ndarray) -> list:
        """Runs detection on an input image.

        Args:
        input_image: A numpy array in RGB format.

        Returns:
        A list of dictionaries, each containing the landmarks and handedness score for a hand.
        Each landmark has (x, y) where x and y are normalized coordinates [0, 1].
        The order of the 21 hand landmarks follows MediaPipe hand landmark model:
        [WRIST, THUMB_CMC, THUMB_MCP, THUMB_IP, THUMB_TIP, INDEX_FINGER_MCP, INDEX_FINGER_PIP, 
         INDEX_FINGER_DIP, INDEX_FINGER_TIP, MIDDLE_FINGER_MCP, MIDDLE_FINGER_PIP, MIDDLE_FINGER_DIP,
         MIDDLE_FINGER_TIP, RING_FINGER_MCP, RING_FINGER_PIP, RING_FINGER_DIP, RING_FINGER_TIP,
         PINKY_MCP, PINKY_PIP, PINKY_DIP, PINKY_TIP]
        """
        
        # set image flag to ensure image is not modified
        input_image.flags.writeable = False
        
        # detect hand landmarks
        detection_result = self.detector.process(input_image)
        
        # undo image flag
        input_image.flags.writeable = True
        
        # extract landmarks for all detected hands if they exist
        hands = []
        if detection_result.multi_hand_landmarks:
            # each hand
            for hand_idx, hand_landmarks in enumerate(detection_result.multi_hand_landmarks):
                landmarks_array = []
                
                # each landmark
                for idx, landmark in enumerate(hand_landmarks.landmark):
                    landmarks_array.append((landmark.x, landmark.y))
                
                # get handedness score if available
                hand_score = 0.0
                if detection_result.multi_handedness and hand_idx < len(detection_result.multi_handedness):
                    handedness = detection_result.multi_handedness[hand_idx]
                    if handedness.classification:
                        hand_score = handedness.classification[0].score
                
                # add hand to hands list
                hands.append({
                    'landmarks': landmarks_array,
                    'score': hand_score
                })
        
        return hands

    def preprocess(self, frame: np.ndarray) -> np.ndarray:
        """Performs preprocessing steps on incoming image.

        Args:
        frame: A [height, width, 3] numpy array in BGR format.

        Returns:
        A numpy array in RGB format ready for MediaPipe processing.
        """
        
        # convert BGR to RGB (MediaPipe expects RGB)
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        return rgb_frame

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
        # configure and start diagnostics publishing
        self._diag_pub = self.create_publisher(DiagnosticArray, '/diagnostics', 1)
        self._diag_timer = self.create_timer(1., self.publish_diagnostics)

        self._image_sub = self.create_subscription(
            Image,
            self.get_parameter('camera_topic').value,
            self.image_callback,
            10
        )
        self._compute_enable_sub = self.create_subscription(
            Bool,
            self.get_parameter('compute_enable_topic').value,
            self.compute_enable_callback,
            10
        )

        self._detection_pub = self.create_publisher(
            Hand2DArray,
            self.get_parameter('detection_topic').value,
            1
        )

        # initialize the MediaPipe Hands detector
        # Using the Solutions API which is compatible and doesn't require .task files
        self.detector = mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=self.get_parameter('max_num_hands').value,
            min_detection_confidence=self.get_parameter('min_detection_confidence').value,
            min_tracking_confidence=self.get_parameter('min_tracking_confidence').value
        )

        self.get_logger().info('embrace_hand_detection is configured, but not yet active')
        return TransitionCallbackReturn.SUCCESS

    def on_activate(self, state: State) -> TransitionCallbackReturn:
        """Activate the model handler."""
        self.get_logger().info('embrace_hand_detection is active and running')
        return super().on_activate(state)

    def on_deactivate(self, state: State) -> TransitionCallbackReturn:
        """Deactivate the model handler."""
        self.should_compute = False
        self.get_logger().info('embrace_hand_detection is stopped (inactive)')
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
        self.destroy_publisher(self._detection_pub)

        self.get_logger().info('embrace_hand_detection finalized.')
        return TransitionCallbackReturn.SUCCESS

    #################################

    def publish_diagnostics(self):
        """Publish the current diagnostic status."""
        arr = DiagnosticArray()
        msg = DiagnosticStatus(
            level=DiagnosticStatus.OK,
            name='/skill/embrace_gesture/embrace_hand_detection',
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
