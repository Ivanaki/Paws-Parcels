using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;
using UnityEngine.SceneManagement;

// Apply to the serialized WebGL scene copies only. Core is built through Addressables.
[BuildCallbackVersion(2)]
internal sealed class WebGrass : IProcessSceneWithReport
{
    private const float DetailDistance = 60f;

    // WebMenuContent (-10) replaces TerrainData with a clone. Match the original first.
    public int callbackOrder => -20;

    public void OnProcessScene(Scene scene, BuildReport report)
    {
        if (report == null ? !ParcelsWebBuild.BuildingWebContent : report.summary.platform != BuildTarget.WebGL)
            return;

        if (scene.path != "Assets/MotorHome/Scenes/MainMenu.unity" &&
            scene.path != "Assets/MotorHome/Scenes/Core.unity")
            return;

        var grass = AssetDatabase.LoadAssetAtPath<TerrainData>("Assets/MotorHome/Terrains/New Terrain 1.asset");
        if (!grass)
            return;

        foreach (var root in scene.GetRootGameObjects())
        foreach (var terrain in root.GetComponentsInChildren<Terrain>(true))
        {
            if (terrain.terrainData != grass || terrain.detailObjectDistance <= DetailDistance)
                continue;

            terrain.detailObjectDistance = DetailDistance;
            Debug.Log($"WebGL grass in {scene.name}: detail distance {terrain.detailObjectDistance} m");
        }
    }
}
