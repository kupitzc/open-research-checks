# Game input, menus and saved progress

Source-only components from two editions of Slingers. Each uses public APIs of its respective engine. The original revision, input path and before-and-after SHA-256 for each extracted file are in [the source manifest](SOURCE.json).

## Unity

Copy `unity/Runtime` and `unity/Editor` into an `Assets/OpenGameInterface` directory in a Unity 6 project. With the built-in JSON serialization module enabled, choose **Open Game Interface → Run fixture checks**. The check creates a new temporary save directory and removes it when finished.

| Component | Behavior |
| --- | --- |
| `RawPad` and `ControlBinding` | Learn button, hat and signed-axis bindings from rest and active observations. The caller supplies the controller samples. An axis displaced in the negative direction still maps the intended action to positive strength. |
| `DirectionalFocus.Move` | Move a menu cursor towards a control ahead of it, with a penalty for distance across the requested direction. Takes a list of screen-space rectangles and returns a cursor position. |
| `ProgressJournal` | Store completion counts and best times in up to three regions, including three optional routes per region. Loading checks a primary file, then a backup. Call `ProgressJournal.Load(directory)` with an existing directory for your own application. |
| `WorldSurfaceTextureImport` | Optional editor preset for two named color maps. It changes import settings only for the paths explicitly listed in the script. Supply your own textures and edit the paths as appropriate. |

In a fresh Unity 6000.0.77f1 project, the fixture compiled and ran in the editor. It checked move direction, a menu edge, button/hat/axis learning, persistence after reopening and recovery of an earlier valid save after corrupting the primary file. No hardware device is required for this fixture.

## Unreal

Copy `unreal/OpenGameProfile` into your project's `Plugins` directory and enable the plugin. A C++ module that uses `OpenGameSave.h` must include `OpenGameProfile` among its module dependencies. `UOpenGameSave::LoadOrCreateProfile()` provides versioned local settings and progress fields. Keep a reflected reference while editing the object, then call `UOpenGameSave::SaveProfile(profile)`. The implementation uses its own `OpenGamePreferencesV1` save slot, clamps nonfinite and out-of-range values, and rejects an unrecognized schema when saving.

Unreal Engine 5.8 compiled and packaged the plugin for Win64 Development and Shipping. This check covers the reflection headers, source and module linkage. In-game save/load and device-specific accessibility behavior are unverified on Unreal. Neither engine's binaries nor commercial asset packs are included.
