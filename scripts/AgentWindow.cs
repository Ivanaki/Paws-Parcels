// Installed only in managed worktrees, outside game assemblies.
using System;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

[InitializeOnLoad]
internal static class AgentWindow
{
    static AgentWindow()
    {
        const string file = "Library/agent-window.txt";
        if (!File.Exists(file)) return;
        var options = File.ReadAllLines(file);
        EditorApplication.updateMainWindowTitle += title => title.title = options[0] + " | " + title.title;
        EditorApplication.delayCall += () =>
        {
            EditorApplication.UpdateMainWindowTitle();
            if (SessionState.GetBool("AgentWindow.Started", false)) return;
            SessionState.SetBool("AgentWindow.Started", true);
            if (options.Length > 1 && !EditorApplication.isPlayingOrWillChangePlaymode)
            {
                var path = options[1];
                if (path.EndsWith(".prefab", StringComparison.OrdinalIgnoreCase))
                {
                    if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
                    EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
                    var stage = PrefabStageUtility.OpenPrefab(path);
                    if (stage == null || stage.assetPath != path)
                    {
                        Debug.LogError("[AgentWindow] Cannot open " + path);
                        return;
                    }
                    Debug.Log("[AgentWindow] Prefab " + stage.assetPath);
                }
                else
                {
                    if (!EditorSceneManager.SaveCurrentModifiedScenesIfUserWantsTo()) return;
                    EditorSceneManager.OpenScene(path);
                }
            }
            Debug.Log("[AgentWindow] Ready " + options[0]);
        };
    }
}
