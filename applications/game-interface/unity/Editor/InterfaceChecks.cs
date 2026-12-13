using System;
using System.IO;
using OpenGameInterface;
using UnityEditor;
using UnityEngine;

public static class InterfaceChecks
{
    static void Check(bool value, string message)
    {
        if (!value) throw new InvalidOperationException(message);
    }

    [MenuItem("Open Game Interface/Run fixture checks")]
    public static void Run()
    {
        var rest = new RawPad(3, 2, 1);
        var motion = rest.Copy();
        motion.axes[2] = short.MinValue;
        Check(ControlBinding.Learn(rest, motion, false, out var axis), "Learn axis");
        Check(axis.index == 2 && axis.Value(motion) == 1f, "Negative axis normalization");
        motion = rest.Copy();
        motion.buttons[1] = true;
        Check(ControlBinding.Learn(rest, motion, true, out var button)
              && button.index == 1 && button.Value(rest) == 0 && button.Value(motion) == 1, "Learn button");
        motion = rest.Copy();
        motion.hats[0] = 2;
        Check(ControlBinding.Learn(rest, motion, true, out var hat)
              && hat.kind == ControlBinding.Hat && hat.Value(motion) == 1, "Learn hat");

        var controls = new[] { new Rect(0, 0, 20, 20), new Rect(40, 0, 20, 20), new Rect(30, 40, 20, 20) };
        Check(DirectionalFocus.Move(controls, new Vector2(9, 9), Vector2Int.right) == controls[1].center, "Directional menu navigation");
        Check(DirectionalFocus.Move(controls, controls[0].center, Vector2Int.left) == controls[0].center, "Menu edge");

        string directory = Path.Combine(Path.GetTempPath(), "open-interface-" + Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(directory);
        try
        {
            var progress = ProgressJournal.Load(directory);
            progress.Complete(1, 45f, contract: 0);
            progress.Complete(1, 30f, contract: 1);
            var saved = ProgressJournal.Load(directory).For(1);
            Check(saved.bestSeconds == 30 && saved.ContractsCleared == 2, "Journal round trip");
            var primary = Path.Combine(directory, "open-progress-v1.json");
            // Invalid version is rejected even when a backup is present.
            File.WriteAllText(primary, "{\"version\":-1}");
            var recovered = ProgressJournal.Load(directory).For(1);
            Check(recovered.bestSeconds == 45 && recovered.ContractsCleared == 1, "Backup recovery");
        }
        finally
        {
            Directory.Delete(directory, true);
        }
        Debug.Log("Open Game Interface synthetic controller, menu and persistence checks passed.");
    }
}
