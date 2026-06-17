"""Start the embrace gesture hand classification node."""

import embrace_gesture.hand_classification

import rclpy
from rclpy.executors import MultiThreadedExecutor


def main():
    """Start the hand classification executor."""
    rclpy.init()

    node = embrace_gesture.hand_classification.EmbraceHandClassification()
    executor = MultiThreadedExecutor()
    executor.add_node(node)

    try:
        executor.spin()
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        node.get_logger().info('Shutting down hand classification executor')
        node.destroy_node()


if __name__ == '__main__':
    main()
