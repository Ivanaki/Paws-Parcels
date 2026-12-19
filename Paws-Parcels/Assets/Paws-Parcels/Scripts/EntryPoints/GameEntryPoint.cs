using System;
using System.Collections;
using Game.Params;
using MotorHome.Scripts;
using Paws_Parcels.Scripts.Saves.States;
using R3;
using UI;
using UnityEngine;
using UnityEngine.SceneManagement;
#if UNITY_WEBGL && !UNITY_EDITOR
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;
#endif
using Zenject;
using Object = UnityEngine.Object;

namespace Game.Root
{
    public class GameEntryPoint : IInitializable
    {
        private readonly UIGameView _uiGameView;
        private readonly Coroutines _coroutines;
        private readonly SettingsStateProvider _settingsStateProvider;

        private BaseEnterParams _currentBaseEnterParams = null;
        private string _currentLoadingScene = string.Empty;

        private GameEntryPoint(UIGameView uiGameView, Coroutines coroutines, SettingsStateProvider settingsStateProvider)
        {
            _uiGameView = uiGameView;
            _coroutines = coroutines;
            _settingsStateProvider = settingsStateProvider;
        }

        //initialize перед всеми остальными
        public void Initialize()
        {
            var result = _settingsStateProvider.LoadSettingsState();
            if (!result)
            {
                Debug.Log($"Failed to load settings state => creating baseSettingsState");
                _settingsStateProvider.ResetSettingsState();
            }
            
#if UNITY_WEBGL && !UNITY_EDITOR
            _coroutines.StartCoroutine(StartWebGame());
#else
            RunGame();
#endif
        }

#if UNITY_WEBGL && !UNITY_EDITOR
        private IEnumerator StartWebGame()
        {
            // Optional launch setting. Leave the default WebGL pacing untouched otherwise.
            if (Uri.TryCreate(Application.absoluteURL, UriKind.Absolute, out var url) &&
                Array.IndexOf(url.Query.TrimStart('?').Split('&'), "cap60") >= 0)
                Application.targetFrameRate = 60;

            SceneManager.sceneLoaded += ConfigureWebTerrain;
            yield return Services.LocalizationService.PreloadWebStrings(_settingsStateProvider.SettingsProxy.LanguageCode.Value);
            RunGame();
        }

        private static void ConfigureWebTerrain(Scene scene, LoadSceneMode mode)
        {
            // URP Terrain Lit's add pass exceeds WebGL 2's 16 samplers when
            // normal and mask maps are both enabled. Keep the diffuse layers.
            foreach (var terrain in Terrain.activeTerrains)
            {
                if (terrain.gameObject.scene != scene)
                    continue;

                var data = terrain.terrainData;
                var layers = data.terrainLayers;
                bool changed = false;
                foreach (var layer in layers)
                {
                    if (!layer || !layer.maskMapTexture)
                        continue;

                    layer.maskMapTexture = null;
                    changed = true;
                }
                if (changed)
                    data.terrainLayers = layers;
            }
        }
#endif
        
        private void RunGame()
        {
            var nameScene = Scenes.MAINMENU;
#if UNITY_EDITOR
            nameScene = SceneManager.GetActiveScene().name;

            if ( nameScene != Scenes.MAINMENU && nameScene != Scenes.CORE && nameScene != Scenes.BOOT)
            {
                return;
            }
            
            if (nameScene == Scenes.MAINMENU)
            {
                _currentBaseEnterParams = new MainMenuEnterParams("", "", 
                    false, "быстрый старт из GameEntryPoint 57 строчка");
                _currentLoadingScene = Scenes.MAINMENU;
                return;
            }
            
            if (nameScene == Scenes.CORE)
            {
                _currentBaseEnterParams = new CoreEnterParams("", LoadType.Continue, Guid.Empty);
                _currentLoadingScene = Scenes.CORE;
                return;
            }
            
            if (nameScene == Scenes.BOOT)
            {
                nameScene = Scenes.MAINMENU;
            }
#endif
            ScenesLoad(nameScene);
        }
        
        public void ScenesLoad(string sceneName, BaseEnterParams baseEnterParams = null)
        {
#if UNITY_WEBGL && !UNITY_EDITOR
            if (_currentLoadingScene == sceneName)
                return;
#endif
            _currentBaseEnterParams = baseEnterParams;
            _currentLoadingScene = sceneName;
            
            switch (sceneName)
            {
                case Scenes.MAINMENU:
                    _coroutines.StartCoroutine(LoadAndStartMainMenu());
                    break;

                case Scenes.CORE: 
                    _coroutines.StartCoroutine(LoadAndStartCore());
                    break;
                
                default:
                    Debug.LogError("Unknown scene name");
                    break;
            }
        }
        
        private IEnumerator LoadAndStartMainMenu()
        {
            _uiGameView.ShowLoadingScreen();
            
            yield return LoadScene(Scenes.BOOT);
            yield return LoadScene(Scenes.MAINMENU);
            yield return new WaitForSeconds(0.3f);
            Debug.Log($"Scene {_currentLoadingScene} is loaded");
        }
        
        
        private IEnumerator LoadAndStartCore()
        {
            _uiGameView.ShowLoadingScreen();
            
            yield return LoadScene(Scenes.BOOT);
#if UNITY_WEBGL && !UNITY_EDITOR
            if (!Application.CanStreamedLevelBeLoaded(Scenes.CORE))
            {
                Debug.Log("WebGL: loading Core via Addressables");
                var scene = Addressables.LoadSceneAsync(Scenes.CORE, LoadSceneMode.Single);
                yield return scene;
                // Single-mode scene changes release the previous Addressable scene.
                if (scene.IsValid() && scene.Status == AsyncOperationStatus.Failed)
                {
                    Debug.LogException(scene.OperationException);
                    Addressables.Release(scene);
                    var message = _settingsStateProvider.SettingsProxy.LanguageCode.Value == "ru"
                        ? "Не удалось загрузить карту. Проверьте подключение и повторите попытку."
                        : "Could not load the map. Check your connection and try again.";
                    ScenesLoad(Scenes.MAINMENU, new MainMenuEnterParams(Scenes.BOOT, "Core download failed", true, message));
                }
                yield break;
            }
#endif
            yield return LoadScene(Scenes.CORE);
            yield return new WaitForSeconds(0.3f);
            //Debug.Log($"Scene {_currentLoadingScene} is loaded");
        }
        
        
        private IEnumerator LoadScene(string sceneName)
        {
            yield return SceneManager.LoadSceneAsync(sceneName);
        }
        
        public BaseEnterParams GetSceneEnterParams(string sceneName)
        {
            if (sceneName != _currentLoadingScene)
            {
                Debug.Log($"Scene {_currentLoadingScene} is bug");
            }

            if (_currentBaseEnterParams == null)
            {
                Debug.Log($"Scene {_currentLoadingScene} is bug");
            }
            
            var cur =  _currentBaseEnterParams;
            _currentBaseEnterParams = null;
            
            return cur;
        }
        
        
        public void SceneLoaded(string sceneName)
        {
            if (sceneName != _currentLoadingScene)
            {
                Debug.Log($"Scene {_currentLoadingScene} is bug");
            }

            _currentLoadingScene = string.Empty;
            
            _uiGameView.HideLoadingScreen();
        }
    }
    
    public class Coroutines : MonoBehaviour { }
}
