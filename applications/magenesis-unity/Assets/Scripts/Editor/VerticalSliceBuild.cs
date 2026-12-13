using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using Magenesis.UI;

namespace Magenesis.Editor
{
    public static class VerticalSliceBuild
    {
        private const string ScenePath = "Assets/Scenes/VerticalSlice.unity";
        private const string BuildExe = "Builds/Magenesis_VerticalSlice/Magenesis.exe";

        [MenuItem("Magenesis/Create Vertical Slice Scene")]
        public static void CreateScene()
        {
            Directory.CreateDirectory("Assets/Scenes");
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);

            var camGo = new GameObject("Main Camera", typeof(Camera), typeof(AudioListener));
            var cam = camGo.GetComponent<Camera>();
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.05f, 0.05f, 0.08f, 1f);
            cam.orthographic = true;
            camGo.tag = "MainCamera";

            var appGo = new GameObject("VerticalSliceApp", typeof(VerticalSliceApp));
            EditorSceneManager.MarkSceneDirty(scene);
            EditorSceneManager.SaveScene(scene, ScenePath);

            EditorBuildSettings.scenes = new[]
            {
                new EditorBuildSettingsScene(ScenePath, true)
            };
            AssetDatabase.SaveAssets();
            Debug.Log("[Magenesis] Saved VerticalSlice scene at " + ScenePath);
        }

        [MenuItem("Magenesis/Build Windows Vertical Slice")]
        public static void BuildWindows()
        {
            CreateScene();

            PlayerSettings.productName = "Magenesis";
            PlayerSettings.companyName = "NPG Studio";
            PlayerSettings.bundleVersion = "0.5.0-dice-alchemy";
            PlayerSettings.fullScreenMode = FullScreenMode.Windowed;
            PlayerSettings.defaultScreenWidth = 1600;
            PlayerSettings.defaultScreenHeight = 900;
            PlayerSettings.resizableWindow = true;

            Directory.CreateDirectory(Path.GetDirectoryName(BuildExe));

            var options = new BuildPlayerOptions
            {
                scenes = new[] { ScenePath },
                locationPathName = BuildExe,
                target = BuildTarget.StandaloneWindows64,
                options = BuildOptions.None
            };

            BuildReport report = BuildPipeline.BuildPlayer(options);
            if (report.summary.result != BuildResult.Succeeded)
            {
                throw new Exception($"[Magenesis] Windows build failed: {report.summary.result} (errors={report.summary.totalErrors})");
            }
            Debug.Log($"[Magenesis] Windows Vertical Slice build SUCCEEDED: {BuildExe} ({report.summary.totalSize} bytes)");
        }
    }
}
