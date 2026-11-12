---
name: input-system
description: >
  Пакет ввода вместо Input.GetKey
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
