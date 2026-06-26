# EMBRACE High Priority Gesture Skill

`embrace_gesture` is a ROS 2 lifecycle skill that runs hand landmark detection and ONNX-based classification over a configurable observation window, then returns whether a target gesture class was detected above a configured threshold.


This skill is published as a reusable open-source module for the ROS 2 community, developed as part of the EMBRACE project under the ARISE programme. It is designed so that third-party developers can integrate their own custom gesture classification models easily. As a key element of intuitive multimodal communication is body language our reusable module focuses on gesture detection, in particular, we target high-priority gestures, as they present a meaningful way to enrich existing systems with multimodal interaction.

> This sub-project has received funding from the European Union's Horizon Europe research and innovation programme under Open Call 1 of ARISE grant agreement no. 101135784.

## Disclaimer

This software is provided as a reference implementation for research and development purposes. It is **not** certified for use in medical or clinical applications. The default classifier is an intentional example stub and should be replaced before use. iBreve Ltd accepts no liability for any use of this software. See the [License](#license) section for full terms.

## Design Rationale

Gesture classification is implemented through ONNX inference on normalized hand landmarks produced by a dedicated detection stage. This two-node pipeline separates landmark extraction from classification so that either stage can be replaced independently. The `predict()` and `preprocess()` methods in `hand_classification.py` are the primary integration points for custom models and preprocessing, keeping the skill infrastructure unchanged.

## What It Does

For each action goal, the skill node:

1. Enables inference on the hand detection and hand classification nodes.
2. Subscribes to gesture labels published by the hand classification node.
3. Aggregates per-hand class counts during the configured duration.
4. Returns `found=true` when any hand's target class ratio exceeds the request threshold.

The hand detection node:

1. Subscribes to camera frames (`sensor_msgs/Image`).
2. Runs MediaPipe hand landmark detection per frame.
3. Publishes normalized hand landmarks (`embrace_gesture_skill_msgs/Hand2DArray`).

The hand classification node:

1. Subscribes to hand landmarks published by the hand detection node.
2. Runs ONNX classification on normalized hand landmarks.
3. Publishes classified gesture labels.
4. Publishes a high-priority signal when the configured high-priority class is detected.

The skill closes a perception-to-action loop: a sustained high-priority gesture is detected, classified over a time window, and converted into a discrete decision (`found=true`), a high-priority ROS 2 signal, and an optional context-broker event that any robot or supervisory system can act on.

## Connection with ARISE

This module is one of two reusable EMBRACE skills (`embrace_gesture` and `embrace_posture`) published for the ROS 2 community as part of the ARISE programme.

- **ROS 2 / Vulcanexus.** The skill is a native ROS 2 lifecycle node set, built and run on Vulcanexus (ROS 2 Jazzy). Its skill and action structure follow the ROS4HRI standard-skill convention, using the `std_skills` action interface — the same structure provided by the ROS4HRI [`rpk`](https://ros4hri.github.io/tools/rpk.html) code-generation tool.
- **FIWARE / NGSI-LD.** High-priority detections can optionally be reported as `EmbraceEvent` NGSI-LD entities to an Orion-LD context broker (see [Optional Orion-LD Reporting](#optional-orion-ld-reporting)).
- **ROS4HRI / REP-155.** Hand landmarks use `hri_msgs/NormalizedPointOfInterest2D` (see [ROS4HRI Compatibility](#ros4hri-compatibility)).

## Target Platforms

| Target platform category | Tested on | Expected compatibility | Not supported or unknown |
|---|---|---|---|
| Social robot based on Arm Cortex hardware | Embodied setup using Raspberry Pi 5-based edge hardware running the full ROS 2 perception stack, including camera-based input and a screen-based interactive agent. | ROS 2 Jazzy/Vulcanexus- based ARM robots using RPi 5 or equivalent hardware and consuming the module outputs (e.g. future Reachy Mini versions). | Platforms other than the RPi 5 (ARM) and x86_64 Linux environments have not been validated. |
| External Sensors | RGB camera (Raspberry Pi Camera v3). Resolution (H/V): 4608 × 2592 pixels | Most ROS 2 `sensor_msgs/Image` sources via topic remap | Depth/RGB-D and multi-camera fusion not used |
| Social robot based on x86_64 hardware | Additional screen-based agent validation on x86_64 systems / ROS 2 Jazzy/Vulcanexus-compatible x86_64 Linux systems, including laptops, mini PCs and robot controllers capable of running the perception modules or consuming their outputs. | Platforms other than the RPi 5 (ARM) and x86_64 Linux environments have not been validated. |
| Integrated Sensors | Standard integrated device RGB cameras like Chicony Electronics ACER QHD user-facing camera or equivalent embedded sensors. Resolution (Horizontal/Vertical): 2560 × 1440 pixels | Most standard RGB cameras via ROS 2 `sensor_msgs/Image` topic remap | Depth/RGB-D and multi-camera fusion not used |
| Simulation | Mock / recorded image topic + bundled model | RViz / any ROS 2 image source | No 3D simulator used |

## Robot Missions and Tasks

| Mission | Contributes | How |
|---|---|---|
| Operator monitoring / assistance | Yes | Core use case: detect a high-priority "call-for-assistance" gesture and raise a priority event/alert. |
| Safety-aware task execution | Yes | The high-priority signal can pause or redirect a robot when a person signals. |
| Human-aware navigation | Yes (indirect) | High-priority human cues can gate or trigger navigation behaviours. |
| Teleoperation or remote supervision | Yes (indirect) | Priority events can notify a remote supervisor or dashboard via Orion-LD |
| Other - Assisted-care / social HRI | Yes | Primary validated use case: Multimodal interaction for older adults through gesture or posture in assisted-living environments. |

## Off-the-shelf Capabilities

| Capability | Input | Output | Interface | Status |
|---|---|---|---|---|
| High-priority gesture recognition | `sensor_msgs/Image` | Gesture labels + `/priority` Bool + action `found` | ROS 2 action / topics | Implemented & tested (with example model) |
| Context-broker event reporting | Detected high-priority class | `EmbraceEvent` NGSI-LD entity | NGSI-LD / HTTP (Orion-LD) | Implemented (optional) |
| Lifecycle + diagnostics | — | `/diagnostics` (`DiagnosticArray`) | ROS 2 lifecycle | Implemented |

## Requirements

- ROS 2 Jazzy, or a compatible ROS 2 distribution with `rclpy` lifecycle support
- Python 3.10 or higher
- Python dependencies: `onnxruntime`, `opencv-python`, `numpy`, `aiohttp`, `cv_bridge`, `hri_msgs`, `mediapipe`

## Quick Start (Hello World)

The hello world proves a successful installation without any camera, robot or trained model.

Build the skill and its message package, then run the smoke test, which loads the bundled placeholder model and exercises the message/action types and package resources. Build from the `ros2_ws/` workspace:

```bash
cd ros2_ws
colcon build --packages-select embrace_gesture embrace_gesture_skill_msgs
source install/setup.bash
colcon test --packages-select embrace_gesture --pytest-args -k test_hello_world
```

Expected result: the test passes, confirming the action type (`EmbraceGesture`) and messages (`Hand2D`, `Hand2DArray`, `GestureLabelArray`) are available, the package share contains `config/00-defaults.yml` and `models/priority.onnx`, and the skill modules import cleanly. Launching the skill then brings the lifecycle nodes to the **active** state with the action server available on `/skill/embrace_gesture` and healthy `/diagnostics`.

## Model Setup

This skill accepts any ONNX hand classification model. The `preprocess()` and `predict()` methods in `hand_classification.py` handle preprocessing and inference on normalized hand landmarks. These methods are designed so they can be replaced with your own custom implementation.

Placeholder models are bundled for quick setup. By default the skill loads `priority.onnx` from the package share directory, which is installed automatically on build. To use your own model, place it in `embrace_gesture/models/` and set the `gesture_model_name` parameter at launch:

```bash
ros2 launch embrace_gesture embrace_gesture.launch.py \
  gesture_model_name:=your_model.onnx
```

> **Note:** The model input name, shape, and dtype are configured in
> `on_configure()` in `ros2_ws/embrace_gesture/embrace_gesture/hand_classification.py`.
> Update these values to match your model's input specification.


## Model Attribution and License

The bundled ONNX models (`priority.onnx` and `dummy_string.onnx`) are placeholder models for development and testing. They are not intended as a production classifier and should be replaced with your own model.

## Build

Build from the `ros2_ws/` workspace:

```bash
cd ros2_ws
colcon build --packages-select embrace_gesture embrace_gesture_skill_msgs
source install/setup.bash
```

## Run

```bash
ros2 launch embrace_gesture embrace_gesture.launch.py
```

Action endpoint: `/skill/embrace_gesture`

## Basic Demo

Unlike the hello world (which only proves installation), the basic demo runs the full path end-to-end.

1. Provide a camera image stream. From the repository root, you can use the bundled example rosbag (publishes `/camera/image_raw`, which matches the default `camera_topic`):

   ```bash
   ros2 bag play ./examples/embrace_gesture
   ```

   In a second terminal, launch the skill. When using the bundled rosbag, the default `camera_topic` is already correct:

   ```bash
   ros2 launch embrace_gesture embrace_gesture.launch.py
   ```

   For a live camera, remap `camera_topic` as needed:

   ```bash
   ros2 launch embrace_gesture embrace_gesture.launch.py \
     camera_topic:=/my_camera/image_raw
   ```

2. Send an action goal for the class your `predict()` returns:

   ```bash
   ros2 action send_goal /skill/embrace_gesture \
     embrace_gesture_skill_msgs/action/EmbraceGesture \
     "{class_to_look_for: priority, duration_seconds: 3.0, class_appearance_percentage: 0.7}"
   ```

3. **Expected output:** per-frame hand landmarks on `/skill/embrace_gesture/detections`, gesture labels on `/skill/embrace_gesture/gesture`, a `True` on `/skill/embrace_gesture/priority` while the high-priority class is observed, and an action result with `found=true` if the class ratio exceeds the requested threshold within the window. With `use_orion_ld:=true`, an `EmbraceEvent` entity also appears in the Orion-LD broker.

Demo video: **[TO COMPLETE: demo video URL — new recording to be added]**. Screenshots: see `media/screenshots/`.

**Troubleshooting:** if detections are sparse, lower `min_detection_confidence` / `min_tracking_confidence` and ensure the hand is fully visible; verify lifecycle state via `/diagnostics`.

## Published Topics

The hand detection and hand classification nodes publish while inference is enabled (during an active skill goal).

- `/skill/embrace_gesture/detections` — `embrace_gesture_skill_msgs/msg/Hand2DArray`
- `/skill/embrace_gesture/gesture` — `embrace_gesture_skill_msgs/msg/GestureLabelArray`
- `/skill/embrace_gesture/priority` — `std_msgs/msg/Bool` when `high_priority_class` is detected (default: `priority`)

## Action Interface

Action type: `embrace_gesture_skill_msgs/action/EmbraceGesture`

Goal fields:
* `meta` (`std_skills/Meta`): framework metadata; defaults to `caller=''` and `priority=0` and can be left unset for standard use
* `class_to_look_for` (`string`): class label to search for; must match a label returned by your `predict()` implementation
* `duration_seconds` (`float32`): observation window in seconds; must be `> 0`
* `class_appearance_percentage` (`float32`): minimum class ratio in `(0.0, 1.0]`

Result fields:
* `found` (`bool`): whether the target class ratio exceeded the threshold for any detected hand
* `result.error_code` (`uint8`): `0` on success, `255` on error
* `result.error_msg` (`string`): error details when non-zero

Feedback fields:
* `duration_remaining` (`float32`): remaining observation time in seconds
* `message` (`string`): status description

## Example Goal

```bash
ros2 action send_goal /skill/embrace_gesture \
  embrace_gesture_skill_msgs/action/EmbraceGesture \
  "{class_to_look_for: priority, duration_seconds: 3.0, class_appearance_percentage: 0.7}"
```

## Parameters

Defaults are defined in `ros2_ws/embrace_gesture/config/00-defaults.yml`.

### `embrace_gesture` node

| Parameter | Default | Description |
|---|---|---|
| `gesture_topic` | `/skill/embrace_gesture/gesture` | Topic to subscribe to for per-frame gesture labels |
| `compute_enable_topic` | `/skill/embrace_gesture/compute_enable` | Topic used to enable inference during an active goal |
| `nb_duration_splits` | `10` | Number of polling intervals within the observation window |

### `hand_detection` node

| Parameter | Default | Description |
|---|---|---|
| `camera_topic` | `/camera/image_raw` | Camera input topic |
| `detection_topic` | `/skill/embrace_gesture/detections` | Topic to publish per-frame hand landmarks |
| `compute_enable_topic` | `/skill/embrace_gesture/compute_enable` | Topic to subscribe to for enabling inference |
| `max_num_hands` | `2` | Maximum number of hands detected per frame (MediaPipe) |
| `min_detection_confidence` | `0.5` | Minimum hand detection confidence (MediaPipe) |
| `min_tracking_confidence` | `0.5` | Minimum hand tracking confidence (MediaPipe) |

### `hand_classification` node

| Parameter | Default | Description |
|---|---|---|
| `detection_topic` | `/skill/embrace_gesture/detections` | Topic to subscribe to for hand landmarks |
| `gesture_topic` | `/skill/embrace_gesture/gesture` | Topic to publish per-frame gesture labels |
| `high_priority_topic` | `/skill/embrace_gesture/priority` | Topic to publish high-priority detection signal |
| `compute_enable_topic` | `/skill/embrace_gesture/compute_enable` | Topic to subscribe to for enabling inference |
| `gesture_model_name` | `priority.onnx` | ONNX model filename in the package share models directory |
| `high_priority_class` | `priority` | Class label that triggers high-priority topic publishing and Orion-LD reporting |
| `use_orion_ld` | `false` | Enable FIWARE Orion-LD event reporting |
| `orion_ld_url` | `http://localhost:1026` | Base URL for the Orion-LD broker when `use_orion_ld` is true |

## ROS4HRI Compatibility

This skill is designed to work with ROS 2 human perception tooling and can be integrated alongside standard ROS 2 lifecycle and diagnostics systems.

### Keypoint representation

Hand landmarks detected by the hand detection node are carried in `embrace_gesture_skill_msgs/Hand2D` using `hri_msgs/NormalizedPointOfInterest2D` for each of the 21 MediaPipe hand keypoints. Landmark indices follow the constants defined in `Hand2D.msg`.

### Topic compatibility

The hand detection node subscribes to a configurable camera topic (default `/camera/image_raw`) and publishes hand landmarks to `/skill/embrace_gesture/detections`. The hand classification node consumes those landmarks and publishes gesture labels. Topic remapping allows connection to any camera source without modifying the node:

```bash
ros2 launch embrace_gesture embrace_gesture.launch.py \
  camera_topic:=/my_camera/image_raw
```

### Body and person identifiers

Hand detections are indexed per frame by position in the `Hand2DArray` message. The gesture skill aggregates counts per hand index; it does not perform session-level re-identification across frames.

### Diagnostics

The skill, hand detection, and hand classification nodes publish on `/diagnostics` (`diagnostic_msgs/DiagnosticArray`), reporting lifecycle state, compatible with standard ROS 2 monitoring tooling.

Example output from `ros2 topic echo /diagnostics` with both nodes active:

```yaml
---
header:
  stamp:
    sec: 1782296499
    nanosec: 291929513
  frame_id: ''
status:
- level: "\0"
  name: /skill/embrace_gesture/embrace_hand_detection
  message: embrace_gesture model handler is running
  hardware_id: ''
  values:
  - key: Module name
    value: embrace_gesture
  - key: Current lifecycle state
    value: active
  - key: Compute enabled
    value: 'False'
---
header:
  stamp:
    sec: 1782296500
    nanosec: 74099379
  frame_id: ''
status:
- level: "\0"
  name: /skill/embrace_gesture/embrace_hand_classification
  message: embrace_gesture model handler is running
  hardware_id: ''
  values:
  - key: Module name
    value: embrace_gesture
  - key: Current lifecycle state
    value: active
  - key: Compute enabled
    value: 'False'
---
```

## Customising the Classifier

The `predict()` method in `hand_classification.py` is the primary integration point for third-party adaptation: define your gesture rules or custom model preprocessing there without changing the skill infrastructure. The default implementation preprocesses hand landmarks and runs the ONNX model, returning its output as a string label.

### Keypoint structure

The `predict()` method receives a list of 21 `hri_msgs/NormalizedPointOfInterest2D` landmarks for one hand:

* `x`: `0.0` = left of image, `1.0` = right
* `y`: `0.0` = top of image, `1.0` = bottom
* `c`: `0.0`–`1.0`; per-landmark confidence

The default ONNX input shape is `[1, 21, 2]`.

Landmark indices in `Hand2D` (MediaPipe hand landmark model):

| Constant | Landmark |
|---|---|
| `Hand2D.WRIST` | Wrist |
| `Hand2D.THUMB_CMC` | Thumb CMC |
| `Hand2D.THUMB_MCP` | Thumb MCP |
| `Hand2D.THUMP_IP` | Thumb IP |
| `Hand2D.THUMB_TIP` | Thumb tip |
| `Hand2D.INDEX_FINGER_MCP` | Index finger MCP |
| `Hand2D.INDEX_FINGER_PIP` | Index finger PIP |
| `Hand2D.INDEX_FINGER_DIP` | Index finger DIP |
| `Hand2D.INDEX_FINGER_TIP` | Index finger tip |
| `Hand2D.MIDDLE_FINGER_MCP` | Middle finger MCP |
| `Hand2D.MIDDLE_FINGER_PIP` | Middle finger PIP |
| `Hand2D.MIDDLE_FINGER_DIP` | Middle finger DIP |
| `Hand2D.MIDDLE_FINGER_TIP` | Middle finger tip |
| `Hand2D.RING_FINGER_MCP` | Ring finger MCP |
| `Hand2D.RING_FINGER_PIP` | Ring finger PIP |
| `Hand2D.RING_FINGER_DIP` | Ring finger DIP |
| `Hand2D.RING_FINGER_TIP` | Ring finger tip |
| `Hand2D.PINKY_MCP` | Pinky MCP |
| `Hand2D.PINKY_PIP` | Pinky PIP |
| `Hand2D.PINKY_DIP` | Pinky DIP |
| `Hand2D.PINKY_TIP` | Pinky tip |

### Example rule (default stub)

The default implementation is a minimal example that returns the model output as a string label. It is not intended for production use and should be replaced with your own logic.

The labels you return from `predict()` are what you pass as `class_to_look_for` in the action goal. Define your own labels to match your application.

### Integration tips

* Always verify that the input contains 21 hand landmarks before performing inference.
* Both spatial positions and angular relationships between landmarks can be used to define rules.
* Tune MediaPipe detection quality via `min_detection_confidence` and `min_tracking_confidence` on `hand_detection`.
* Ensure the relevant hand is fully visible in frame.
* The hand classification node processes every detected hand in `Hand2DArray`; it publishes one label per detected hand (up to `max_num_hands` per frame).

## Optional Orion-LD Reporting

When `use_orion_ld=true` on the hand classification node, high-priority gesture detections are reported as `EmbraceEvent` entities to Orion-LD over HTTP (`orion_ld_url`).

The DDS / NGSI-LD enabler bridge configuration (domain, topic allow/block lists and the topic-to-`EmbraceEvent` mapping) lives at `config/orionld.json` in the repository root.

Query the broker:

```bash
curl -s 'http://localhost:1026/ngsi-ld/v1/entities?type=EmbraceEvent&options=keyValues' | python3 -m json.tool
```

Example `EmbraceEvent` payload:

```json
{
  "id": "urn:ngsi-ld:EmbraceEvent:embrace_gesture:001",
  "type": "EmbraceEvent",
  "class":  { "type": "Property", "value": "priority" },
  "source": { "type": "Property", "value": "embrace_gesture" },
  "detectedAt": { "type": "Property", "value": "2026-06-30T10:15:00Z" },
  "@context": [
    "https://uri.etsi.org/ngsi-ld/v1/ngsi-ld-core-context.jsonld"
  ]
}
```

Alternatively, the `/skill/embrace_gesture/priority` topic can be bridged to Orion-LD at the DDS layer using the Vulcanexus DDS↔NGSI-LD enabler. The bridge configuration lives at `config/orionld.json` in the repository root and maps the priority topic to an `EmbraceEvent` entity. This has a different entity structure, in that only one entity is created for the skill, and the attribute is simeply whether `priorityDetected` rather than a `class`.

Example bridge configuration:

```json
"ngsild": {
  "topics": {
    "rt/skill/embrace_gesture/priority": {
      "entityType": "EmbraceEvent",
      "entityId": "urn:ngsi-ld:EmbraceEvent:embrace_gesture",
      "attribute": "priorityDetected"
    }
  }
}
```

## Limitations

- **Technical.** The default classifier is a reference example; provide your own ONNX model for real use. Detection quality depends on the chosen model and on hand visibility/confidence; sparse detections are mitigated by tuning the MediaPipe confidence parameters. RGB monocular input.
- **Hardware.** Requires an RGB camera and a ROS 2 Jazzy / Vulcanexus-capable edge device (validated on Raspberry Pi 5 and x86_64). No depth/RGB-D or multi-camera fusion.
- **Untested cases.** Further industrial use cases; compatibility is expected across various ROS 2 platforms.
- **Future work.** Additional work on the exploitation and commercialisation of the developed modules, with broader platform validation as further industrial use cases are addressed.
- **Privacy.** Privacy-by-design: local edge processing; only abstracted hand landmarks and labels leave the perception stage. Not certified for medical/clinical use; the example stub must be replaced before any real use.

## Role in the EMBRACE Demonstrator

This skill was developed and validated as part of the EMBRACE project's demonstrator, an intuitive multimodal interaction system for assisted-care settings. In the demonstrator the gesture skill detected high-priority hand gestures and raised priority signals/events that drove system responses. See `docs/05_role_in_demonstrator.md`.

## Documentation

| Page | Contents |
|---|---|
| `docs/01_arise_context.md` | ARISE context and module overview |
| `docs/02_interfaces.md` | ROS 2, NGSI-LD and ROS4HRI interface details |
| `docs/03_installation_and_hello_world.md` | Installation routes and the hello world |
| `docs/04_basic_demo_how_to_use.md` | Basic demo, configuration and execution paths |
| `docs/05_role_in_demonstrator.md` | Role in the demonstrator |

## Citation and Contact

- **Maintainer:** Seán O'Riordan, iBreve Ltd — [github.com/seanie5011](https://github.com/seanie5011), sean@ibreve.com
- **Acknowledgement:** "This module was developed in the EMBRACE project, funded by the European Union's Horizon Europe programme under Open Call 1 of ARISE, grant agreement no. 101135784."

## Contributors

Copyright (c) 2026 iBreve Ltd. All rights reserved.  
Lead development: [Seán O'Riordan](https://github.com/seanie5011)

## License

The EMBRACE Gesture Skill source code is licensed under the **Apache License, Version 2.0**. Copyright (c) 2026 iBreve Ltd. All rights reserved.

You may use, reproduce, and distribute this work in accordance with the terms of the Apache License 2.0. See the `LICENSE` file for full terms.

The bundled example ONNX models (`priority.onnx`, `dummy_string.onnx`) are development stubs and not licensed separately. See [Model Attribution](#model-attribution-and-license).

This software is provided "as is", without warranty of any kind. iBreve Ltd shall not be liable for any damages arising from the use of this software. See Sections 7 and 9 of the Apache License 2.0 for the full liability exclusion and disclaimer of warranties.
