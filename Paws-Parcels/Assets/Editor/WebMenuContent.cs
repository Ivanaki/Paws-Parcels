using System.Collections.Generic;
using System.Linq;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEditor.Rendering;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.SceneManagement;

// The fixed menu camera sees only a small part of a duplicate of the game world.
// Only modify the temporary scene Unity gives the player build pipeline.
[BuildCallbackVersion(1)]
public sealed class WebMenuContent : IProcessSceneWithReport
{
    public int callbackOrder => -10;

    public void OnProcessScene(Scene scene, BuildReport report)
    {
        if (!ParcelsWebBuild.BuildingWebContent || scene.name != Game.Root.Scenes.MAINMENU)
            return;

        var roots = scene.GetRootGameObjects();
        var camera = roots.Select(root => root.GetComponent<Camera>())
            .First(c => c && c.CompareTag("MainCamera"));
        var planes = GeometryUtility.CalculateFrustumPlanes(
            Matrix4x4.Perspective(camera.fieldOfView, 16f / 9f, camera.nearClipPlane, 72f)
            * camera.worldToCameraMatrix);

        foreach (var root in roots)
        {
            if (root.name is "Prog" or "CutScenes" or "RespawnPoints" or "Hints")
            {
                Object.DestroyImmediate(root);
                continue;
            }

            if (root.name != "Env")
                continue;

            foreach (var child in root.GetComponentsInChildren<Transform>(true))
                if (child && !child.gameObject.activeSelf)
                    Object.DestroyImmediate(child.gameObject);

            // No gameplay physics or road authoring data is needed behind the menu.
            foreach (var collider in root.GetComponentsInChildren<Collider>())
                Object.DestroyImmediate(collider);
            foreach (var script in root.GetComponentsInChildren<MonoBehaviour>())
                if (script && script.GetType().Namespace?.StartsWith("EasyRoads3D") == true)
                    Object.DestroyImmediate(script);

            foreach (var renderer in root.GetComponentsInChildren<MeshRenderer>())
            {
                var bounds = renderer.bounds;
                bounds.Expand(12f); // keep nearby shadow casters
                if (GeometryUtility.TestPlanesAABB(planes, bounds))
                    continue;

                var filter = renderer.GetComponent<MeshFilter>();
                if (filter)
                    filter.sharedMesh = null;
                renderer.sharedMaterials = System.Array.Empty<Material>();
                renderer.enabled = false;
            }

            foreach (var terrain in root.GetComponentsInChildren<Terrain>())
            {
                var data = Object.Instantiate(terrain.terrainData);
                var layers = data.terrainLayers;
                for (int i = 0; i < layers.Length; i++)
                {
                    if (!layers[i]) continue;
                    layers[i] = Object.Instantiate(layers[i]);
                    layers[i].maskMapTexture = null;
                    layers[i].normalMapTexture = null;
                }
                data.terrainLayers = layers;
                terrain.terrainData = data;
            }
        }
    }
}

// Both scenes use realtime lighting and exponential-squared fog.
public sealed class WebShaderVariants : IPreprocessShaders
{
    public int callbackOrder => 1000;

    private static readonly ShaderKeyword[] Unused = {
        new("LIGHTMAP_ON"), new("DYNAMICLIGHTMAP_ON"), new("LIGHTMAP_SHADOW_MIXING"),
        new("SHADOWS_SHADOWMASK"), new("_LIGHT_COOKIES"), new("FOG_LINEAR"), new("FOG_EXP")
    };

    public void OnProcessShader(Shader shader, ShaderSnippetData snippet, IList<ShaderCompilerData> variants)
    {
        if (!ParcelsWebBuild.BuildingWebContent)
            return;

        for (int i = variants.Count - 1; i >= 0; i--)
        {
            var keywords = variants[i].shaderKeywordSet;
            foreach (var keyword in Unused)
            {
                if (!keywords.IsEnabled(keyword)) continue;
                variants.RemoveAt(i);
                break;
            }
        }
    }
}
