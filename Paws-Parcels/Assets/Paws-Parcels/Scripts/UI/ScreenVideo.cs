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
            // Boot and UIRoot share one browser overlay across scene changes.
            if (_webFile == "LoadingScreenFullHD.mp4" && ParcelsLoadingVideo(1) != 0)
                return;
            player.source = VideoSource.Url;
            player.url = $"{Application.streamingAssetsPath}/Videos/{System.Uri.EscapeDataString(_webFile)}";
#else
            player.clip = _clip;
#endif
            player.Play();
        }

#if UNITY_WEBGL && !UNITY_EDITOR
        [System.Runtime.InteropServices.DllImport("__Internal")]
        internal static extern int ParcelsLoadingVideo(int visible);
#endif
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
            AddVideo(EncodeWebVideo(root + "Art/AllUi/LoadingScreen/LoadingScreenFullHD.mp4", true));
            foreach (var file in Directory.GetFiles(root + "Art/Videos", "*.mp4"))
                AddVideo(file);
            foreach (var file in Directory.GetFiles(root + "VideoLerning", "*.mp4"))
                AddVideo(EncodeWebVideo(file));

            void AddVideo(string file) =>
                context.AddAdditionalPathToStreamingAssets(file, "Videos/" + Path.GetFileName(file));
        }

        private static string EncodeWebVideo(string source, bool loading = false)
        {
            var cache = loading ? "Library/WebLoadingLoop" : "Library/WebTutorials";
            Directory.CreateDirectory(cache);
            var output = Path.Combine(cache, Path.GetFileName(source));
            if (File.Exists(output) && File.GetLastWriteTimeUtc(output) >= File.GetLastWriteTimeUtc(source))
                return output;

            var encoder = System.Environment.GetEnvironmentVariable("FFMPEG_PATH");
            if (string.IsNullOrEmpty(encoder))
                encoder = File.Exists(@"C:\ffmpeg\bin\ffmpeg.exe") ? @"C:\ffmpeg\bin\ffmpeg.exe" : "ffmpeg";

            var temp = output + ".tmp.mp4";
            // Seeking at a loop boundary can stall while WebGL occupies the browser main thread.
            var repeat = loading ? "-stream_loop 29 " : "";
            var info = new System.Diagnostics.ProcessStartInfo
            {
                FileName = encoder,
                Arguments = $"-nostdin -loglevel error -y {repeat}-i \"{source}\" -vf scale=-2:540 " +
                    "-c:v libx264 -preset medium -crf 26 -maxrate 1400k -bufsize 2800k " +
                    $"-pix_fmt yuv420p -c:a aac -b:a 96k -movflags +faststart \"{temp}\"",
                UseShellExecute = false,
                CreateNoWindow = true
            };
            using (var process = System.Diagnostics.Process.Start(info))
            {
                process.WaitForExit();
                if (process.ExitCode != 0)
                    throw new BuildFailedException($"FFmpeg failed to encode {source}");
            }
            File.Copy(temp, output, true);
            File.Delete(temp);
            return output;
        }
    }
}
#endif
