# 03 — Installation and Hello World

## Dependencies

| Dependency category | Required for hello world | Required for full demo | Evidence |
|---|---|---|---|
| Operating system | Ubuntu 24.04 (ROS 2 Jazzy-supported) | Ubuntu 24.04 | README / Dockerfile |
| ROS 2 / Vulcanexus | ROS 2 Jazzy / Vulcanexus | ROS 2 Jazzy / Vulcanexus | README |
| Python dependencies | `onnxruntime`, `opencv-python`, `numpy`, `aiohttp`, `cv_bridge`, `hri_msgs`, `mediapipe` | same | `ros2_ws/embrace_gesture/package.xml` / requirements |
| FIWARE / Context Broker | Optional (`use_orion_ld=false`) | Optional | `config/orionld.json`, README |
| Hardware | None — bundled model + mock/recorded image topic | RGB camera (Pi Camera v3) on RPi5 or x86_64 | docs |
| Simulation / recorded data | Mock/recorded image topic; bundled model; smoke test | Live camera | `ros2_ws/embrace_gesture/test/`, `examples/` |

## Build / install

The ROS 2 packages live in the `ros2_ws/` workspace, so build from there:

```bash
cd ros2_ws
colcon build --packages-select embrace_gesture embrace_gesture_skill_msgs
source install/setup.bash
```

## Hello world

The hello world proves a successful installation **without any camera, robot or trained model**. It runs the smoke test, which loads the bundled model and exercises the message/action types and package resources. Run it from the `ros2_ws/` workspace:

```bash
cd ros2_ws
colcon test --packages-select embrace_gesture --pytest-args -k test_hello_world
```

**Expected result:** the test passes, confirming the action type (`EmbraceGesture`) and the skill messages are available, the package share contains `config/00-defaults.yml` and `models/priority.onnx`, and the skill modules import cleanly.

Launching the skill then brings the lifecycle nodes to the **active** state with the action server available on `/skill/embrace_gesture` and healthy `/diagnostics`:

```bash
ros2 launch embrace_gesture embrace_gesture.launch.py
```

The bundled `priority.onnx` and `dummy_string.onnx` are placeholder models for development and testing; provide your own ONNX model for real use.
