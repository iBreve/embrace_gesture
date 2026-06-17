"""Start the embrace gesture hand detection node."""

import embrace_gesture.hand_detection

import rclpy
from rclpy.executors import MultiThreadedExecutor


def main():
    """Start the hand detection executor."""
    rclpy.init()

    node = embrace_gesture.hand_detection.EmbraceHandDetection()
    executor = MultiThreadedExecutor()
    executor.add_node(node)

    try:
        executor.spin()
    except (KeyboardInterrupt, rclpy.executors.ExternalShutdownException):
        node.get_logger().info('Shutting down hand detection executor')
        node.destroy_node()


if __name__ == '__main__':
    main()
