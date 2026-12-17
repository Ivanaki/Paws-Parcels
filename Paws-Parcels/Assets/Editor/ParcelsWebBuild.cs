using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;
using UnityEngine.SceneManagement;

public static class ParcelsWebBuild
{
    [MenuItem("Build/Paws and Parcels/WebGL")]
    public static void Build()
    {
        if (EditorUserBuildSettings.activeBuildTarget != BuildTarget.WebGL)
            throw new BuildFailedException("Switch to Web in Build Profiles before building.");

        var scenes = EditorBuildSettings.scenes.Where(scene => scene.enabled)
            .Select(scene => scene.path).ToArray();
        if (scenes.FirstOrDefault() != "Assets/Paws-Parcels/Scenes/Boot.unity" ||
            !scenes.Contains("Assets/MotorHome/Scenes/MainMenu.unity") ||
            !scenes.Contains("Assets/MotorHome/Scenes/Core.unity"))
            throw new BuildFailedException("Enable Boot first, plus MainMenu and Core in the scene list.");

        var report = BuildPipeline.BuildPlayer(new BuildPlayerOptions
        {
            scenes = scenes,
            locationPathName = "Builds/WebGL",
            target = BuildTarget.WebGL,
            options = BuildOptions.None
        });
        if (report.summary.result != BuildResult.Succeeded)
            throw new BuildFailedException($"WebGL build {report.summary.result}: {report.summary.totalErrors} errors");

        Debug.Log($"WebGL build complete: {report.summary.outputPath} ({report.summary.totalSize:N0} bytes)");
    }
}

// EasyRoads uses shader model 4.5. Replace only the build's scene materials,
// leaving the original scenes and plugin assets intact.
[BuildCallbackVersion(1)]
public sealed class WebRoadMaterials : IProcessSceneWithReport
{
    public int callbackOrder => 0;

    public void OnProcessScene(Scene scene, BuildReport report)
    {
        if (report == null || report.summary.platform != BuildTarget.WebGL)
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
