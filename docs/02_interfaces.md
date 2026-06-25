# 02 — Interfaces

## ROS 2 / Vulcanexus

The skill runs on ROS 2 Jazzy / Vulcanexus and is composed of these nodes: `embrace_gesture` (skill), `hand_detection`, `hand_classification`.

| Element | Name | Type | Description |
|---|---|---|---|
| Node | `embrace_gesture`, `hand_detection`, `hand_classification` | ROS 2 lifecycle nodes | Skill action server + perception nodes |
| Subscribes | `/camera/image_raw` | `sensor_msgs/Image` | Camera input (remappable via `camera_topic`) |
| Publishes | `/skill/embrace_gesture/detections` | `embrace_gesture_skill_msgs/Hand2DArray` | Per-frame hand landmarks |
| Publishes | `/skill/embrace_gesture/gesture` | `embrace_gesture_skill_msgs/GestureLabelArray` | Per-frame gesture labels |
| Publishes | `/skill/embrace_gesture/priority` | `std_msgs/Bool` | High-priority signal (class `priority`) |
| Action | `/skill/embrace_gesture` | `embrace_gesture_skill_msgs/action/EmbraceGesture` | Goal: `class_to_look_for`, `duration_seconds`, `class_appearance_percentage`; result: `found` |
| Parameter | `gesture_model_name`, `high_priority_class`, `use_orion_ld`, MediaPipe thresholds, `camera_topic` | see `ros2_ws/embrace_gesture/config/00-defaults.yml` | Runtime parameters |
| Launch file | `embrace_gesture.launch.py` | ROS 2 / `launch_pal` | Brings up the skill and perception nodes |

### Published topics

- `/skill/embrace_gesture/detections` — `embrace_gesture_skill_msgs/msg/Hand2DArray` (per-frame detections)
- `/skill/embrace_gesture/gesture` — `embrace_gesture_skill_msgs/msg/GestureLabelArray` (per-frame gesture labels)
- `/skill/embrace_gesture/priority` — `std_msgs/msg/Bool`, published while the configured `high_priority_class` (default `priority`) is detected

### Action

Action type: `embrace_gesture_skill_msgs/action/EmbraceGesture` on endpoint `/skill/embrace_gesture`, using the `std_skills` standard-skill action interface from ROS4HRI (the structure provided by the ROS4HRI [`rpk`](https://ros4hri.github.io/tools/rpk.html) tool).

- **Goal:** `class_to_look_for` (string), `duration_seconds` (float32, `> 0`), `class_appearance_percentage` (float32, `(0.0, 1.0]`), `meta` (`std_skills/Meta`, optional)
- **Result:** `found` (bool), `error_code` (uint8: `0` ok / `255` error), `error_msg` (string)
- **Feedback:** `duration_remaining` (float32), `message` (string)

### Parameters

All runtime parameters are defined in `ros2_ws/embrace_gesture/config/00-defaults.yml`. Key parameters include `camera_topic`, `gesture_model_name` (default `priority.onnx`), `high_priority_class` (default `priority`), `use_orion_ld` and `orion_ld_url`. See the README parameter tables for the full list.

## FIWARE / NGSI-LD

When `use_orion_ld=true`, high-priority detections are reported as `EmbraceEvent` entities to an Orion-LD context broker over non-blocking HTTP (`orion_ld_url`). The mapping from a detection to an entity is:

| NGSI-LD entity type | Property | Meaning |
|---|---|---|
| `EmbraceEvent` | `class` | Detected high-priority class label (e.g. `priority`) |
| `EmbraceEvent` | `source` | Originating skill (`embrace_gesture`) |
| `EmbraceEvent` | `detectedAt` | Event timestamp |

Example payload:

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

Query the broker:

```bash
curl -s 'http://localhost:1026/ngsi-ld/v1/entities?type=EmbraceEvent&options=keyValues' | python3 -m json.tool
```

The DDS / NGSI-LD enabler bridge configuration (DDS domain, topic allow/block lists and the topic-to-`EmbraceEvent` mapping) is provided at `config/orionld.json` in the repository root.

NGSI-LD reporting is optional and off by default; the skill is fully functional over ROS 2 alone.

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

## ROS4HRI / REP-155

Hand landmarks are carried in `embrace_gesture_skill_msgs/Hand2D` using `hri_msgs/NormalizedPointOfInterest2D` for each of the 21 MediaPipe hand keypoints. Landmark indices follow the constants defined in `Hand2D.msg`.

The body/hand identifier is a session-scoped transient identifier and is not used for persistent identity tracking or re-identification across sessions.

## Diagnostics

All nodes publish on `/diagnostics` (`diagnostic_msgs/DiagnosticArray`), reporting lifecycle state, compatible with standard ROS 2 monitoring tooling.
