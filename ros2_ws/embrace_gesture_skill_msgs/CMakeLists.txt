cmake_minimum_required(VERSION 3.8)
project(embrace_gesture_skill_msgs)

find_package(ament_cmake_auto REQUIRED)
ament_auto_find_build_dependencies()

find_package(std_msgs REQUIRED)
find_package(hri_msgs REQUIRED)

rosidl_generate_interfaces(${PROJECT_NAME}
  "action/EmbraceGesture.action"
  "msg/GestureLabelArray.msg"
  "msg/Hand2D.msg"
  "msg/Hand2DArray.msg"
  DEPENDENCIES action_msgs std_skills std_msgs hri_msgs
)

ament_export_dependencies(rosidl_default_runtime)

if(BUILD_TESTING)
  ament_auto_find_test_dependencies()
  ament_lint_auto_find_test_dependencies()
endif()

ament_auto_package(USE_SCOPED_HEADER_INSTALL_DIR)