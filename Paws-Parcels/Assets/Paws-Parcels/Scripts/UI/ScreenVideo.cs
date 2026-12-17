using UnityEngine;
using UnityEngine.Video;

namespace UI
{
    [RequireComponent(typeof(VideoPlayer))]
    public sealed class ScreenVideo : MonoBehaviour
    {
        // Web players cannot use imported VideoClips. Keep the desktop clip out of the web build.
#if UNITY_EDITOR || !UNITY_WEBGL
        [SerializeField] private VideoClip _clip;
#endif
        [SerializeField] private string _webFile;

        private void OnEnable()
        {
            var player = GetComponent<VideoPlayer>();
#if UNITY_WEBGL && !UNITY_EDITOR
            player.source = VideoSource.Url;
            player.url = $"{Application.streamingAssetsPath}/Videos/{System.Uri.EscapeDataString(_webFile)}";
#else
            player.clip = _clip;
#endif
            player.Play();
        }
    }
}

#if UNITY_EDITOR
namespace UI.Editor
{
    using System.IO;
    using UnityEditor;
    using UnityEditor.Build;

    internal sealed class WebVideoBuildProcessor : BuildPlayerProcessor
    {
        public override void PrepareForBuild(BuildPlayerContext context)
        {
            if (context.BuildPlayerOptions.target != BuildTarget.WebGL)
                return;

            const string root = "Assets/Paws-Parcels/";
            // Use the existing smaller loading animation on the web.
            AddVideo(root + "Art/AllUi/LoadingScreen/LoadingScreenFullHD.mp4");
            foreach (var file in Directory.GetFiles(root + "Art/Videos", "*.mp4"))
                AddVideo(file);
            foreach (var file in Directory.GetFiles(root + "VideoLerning", "*.mp4"))
                AddVideo(file);

            void AddVideo(string file) =>
                context.AddAdditionalPathToStreamingAssets(file, "Videos/" + Path.GetFileName(file));
        }
    }
}
#endif
