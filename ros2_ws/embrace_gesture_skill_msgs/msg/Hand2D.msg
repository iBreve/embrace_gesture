# This message contains a list of hand keypoints 
# (0, 0) is at top-left corner of image

std_msgs/Header header # Header timestamp should be acquisition time of the original image

# hand key points codes
# Follows MediaPipe standard (17 Oct 2025)
# https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker

uint8 WRIST = 0
uint8 THUMB_CMC = 1
uint8 THUMB_MCP = 2
uint8 THUMP_IP = 3
uint8 THUMB_TIP = 4
uint8 INDEX_FINGER_MCP = 5
uint8 INDEX_FINGER_PIP = 6
uint8 INDEX_FINGER_DIP = 7
uint8 INDEX_FINGER_TIP = 8
uint8 MIDDLE_FINGER_MCP = 9
uint8 MIDDLE_FINGER_PIP = 10
uint8 MIDDLE_FINGER_DIP = 11
uint8 MIDDLE_FINGER_TIP = 12
uint8 RING_FINGER_MCP = 13
uint8 RING_FINGER_PIP = 14
uint8 RING_FINGER_DIP = 15
uint8 RING_FINGER_TIP = 16
uint8 PINKY_MCP = 17
uint8 PINKY_PIP = 18
uint8 PINKY_DIP = 19
uint8 PINKY_TIP = 20

# array of 21 hand key points coordinates, one per hand key point, ordered per hand key points codes
hri_msgs/NormalizedPointOfInterest2D[21] points


