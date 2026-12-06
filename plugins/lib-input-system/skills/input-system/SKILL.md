---
name: input-system
description: >
  Пакет ввода вместо Input.GetKey
activation:
  class: routed
  priority: 80
  task_types: [implementation, refactor, input, ui]
  packages: [com.unity.inputsystem]
  namespaces: [UnityEngine.InputSystem]
  path_patterns:
    - "Assets/**/*.cs"
    - "Assets/**/*.inputactions"
  symbols: [InputAction, PlayerInput, InputSystem, InputControl]
  conflicts: []
  negative_triggers: [legacy-input-prototype]
---

# Input System

Input System (com.unity.inputsystem) — actions, bindings, ремаппинг, геймпады.

```csharp
var move = new InputAction("Move", binding: "<Gamepad>/leftStick");
move.Enable();
Vector2 v = move.ReadValue<Vector2>();
```

PlayerInput + Input Actions asset для ремаппинга в UI. Legacy `Input.GetKey` — только прототип.

Upstream: Unity-Technologies/InputSystem, upstream-version: 1.20.1
