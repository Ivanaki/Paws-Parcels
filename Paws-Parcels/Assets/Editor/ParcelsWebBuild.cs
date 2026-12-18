using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEditor.AddressableAssets;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;
using UnityEngine.SceneManagement;

public static class ParcelsWebBuild
{
    private const string CorePath = "Assets/MotorHome/Scenes/Core.unity";
    internal static bool BuildingWebContent { get; private set; }

    [MenuItem("Build/Paws and Parcels/WebGL")]
    public static void Build()
    {
        if (EditorUserBuildSettings.activeBuildTarget != BuildTarget.WebGL)
            throw new BuildFailedException("Switch to Web in Build Profiles before building.");

        var scenes = EditorBuildSettings.scenes.Where(scene => scene.enabled)
            .Select(scene => scene.path).ToArray();
        if (scenes.FirstOrDefault() != "Assets/Paws-Parcels/Scenes/Boot.unity" ||
            !scenes.Contains("Assets/MotorHome/Scenes/MainMenu.unity") ||
            !scenes.Contains(CorePath))
            throw new BuildFailedException("Enable Boot first, plus MainMenu and Core in the scene list.");

        // Avoid the editor's BuildTimes default, which produces much larger Wasm code.
        var optimization = UnityEditor.WebGL.UserBuildSettings.codeOptimization;
        // Keep the normal scene list for desktop builds and editor play mode.
        var original = EditorBuildSettings.scenes;
        var settings = AddressableAssetSettingsDefaultObject.Settings;
        var guid = AssetDatabase.AssetPathToGUID(CorePath);
        if (!settings || settings.FindAssetEntry(guid) != null)
            throw new BuildFailedException("Expected Addressables settings with Core in the built-in scene list.");
        try
        {
            UnityEditor.WebGL.UserBuildSettings.codeOptimization = UnityEditor.WebGL.WasmCodeOptimization.DiskSize;
            BuildingWebContent = true;
            EditorBuildSettings.scenes = original.Where(scene => scene.path != CorePath).ToArray();
            settings.CreateOrMoveEntry(guid, settings.DefaultGroup).address = Game.Root.Scenes.CORE;
            AssetDatabase.SaveAssets();
            var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
            {
                scenes = scenes.Where(path => path != CorePath).ToArray(),
                locationPathName = "Builds/WebGL",
                target = BuildTarget.WebGL,
                options = BuildOptions.None
            });
            if (report.summary.result != BuildResult.Succeeded)
                throw new BuildFailedException($"WebGL build {report.summary.result}: {report.summary.totalErrors} errors");

            Debug.Log($"WebGL build complete: {report.summary.outputPath} ({report.summary.totalSize:N0} bytes)");
        }
        finally
        {
            UnityEditor.WebGL.UserBuildSettings.codeOptimization = optimization;
            BuildingWebContent = false;
            settings.RemoveAssetEntry(guid);
            EditorBuildSettings.scenes = original;
            AssetDatabase.SaveAssets();
        }
    }
}

// EasyRoads uses shader model 4.5. Replace only the build's scene materials,
// leaving the original scenes and plugin assets intact.
[BuildCallbackVersion(2)]
public sealed class WebRoadMaterials : IProcessSceneWithReport
{
    public int callbackOrder => 0;

    public void OnProcessScene(Scene scene, BuildReport report)
    {
        // Addressables processes scene bundles without a player build report.
        if (report == null ? !ParcelsWebBuild.BuildingWebContent : report.summary.platform != BuildTarget.WebGL)
            return;

        var roads = new Dictionary<Material, Material>();
        foreach (var root in scene.GetRootGameObjects())
        foreach (var renderer in root.GetComponentsInChildren<MeshRenderer>(true))
        {
            var materials = renderer.sharedMaterials;
            bool changed = false;
            for (int i = 0; i < materials.Length; i++)
            {
                var source = materials[i];
                if (!source || source.shader.name != "EasyRoads3D/ER Road")
                    continue;

                if (!roads.TryGetValue(source, out var road))
                {
                    road = new Material(Shader.Find("Universal Render Pipeline/Lit"))
                    {
                        name = source.name + " (Web)",
                        mainTexture = source.mainTexture,
                        mainTextureScale = source.mainTextureScale,
                        mainTextureOffset = source.mainTextureOffset,
                        color = source.color
                    };
                    road.SetFloat("_Smoothness", 0.1f);
                    roads.Add(source, road);
                }
                materials[i] = road;
                changed = true;
            }
            if (changed)
                renderer.sharedMaterials = materials;
        }
        if (roads.Count > 0)
            Debug.Log($"WebGL: replaced {roads.Count} road materials in {scene.name}");
    }
}

// Use the source MP3s for streaming. Imported clips provide playlist metadata
// only on WebGL and must have Preload Audio Data disabled.
internal sealed class WebMusicBuildProcessor : BuildPlayerProcessor
{
    public override void PrepareForBuild(BuildPlayerContext context)
    {
        if (context.BuildPlayerOptions.target != BuildTarget.WebGL)
            return;

        foreach (var file in System.IO.Directory.GetFiles("Assets/Paws-Parcels/Audio/Music", "*.mp3"))
            context.AddAdditionalPathToStreamingAssets(file, "Music/" + System.IO.Path.GetFileName(file));
    }
}
