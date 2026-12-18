# Package a standalone copy so a subsequent Unity build cannot change a tested release.
param([string]$Name = 'Paws-Parcels-Addressables')
$ErrorActionPreference = 'Stop'
if ($Name -notmatch '^[A-Za-z0-9_-]+$') { throw 'Expected a release name without directories.' }
$project = Split-Path $PSScriptRoot
$source = Join-Path $project 'Builds/WebGL'
$release = Join-Path $project "Builds/$Name"
if ((Test-Path $release) -or (Test-Path "$release.zip")) { throw 'Choose a new release name.' }
if (!(Get-ChildItem "$source/StreamingAssets/aa/WebGL/*scenes_all*.bundle")) {
    throw 'Build WebGL from the Paws and Parcels menu first.'
}
$encoder = $env:FFMPEG_PATH
if (!$encoder) {
    $encoder = if (Test-Path 'C:/ffmpeg/bin/ffmpeg.exe') { 'C:/ffmpeg/bin/ffmpeg.exe' } else { 'ffmpeg' }
}
Copy-Item -LiteralPath $source -Destination $release -Recurse
# Six complete cycles give the browser 10.44 seconds before it needs to seek.
$video = "$release/StreamingAssets/Videos/LoadingScreenFullHD.mp4"
& $encoder -nostdin -loglevel error -y -stream_loop 5 -i "$project/Assets/Paws-Parcels/Art/AllUi/LoadingScreen/LoadingScreenFullHD.mp4" -vf scale=-2:540 -c:v libx264 -preset slow -crf 27 -maxrate 1400k -bufsize 2800k -pix_fmt yuv420p -movflags +faststart $video
if ($LASTEXITCODE) { throw 'Loading video encoding failed.' }
# The menu uses Letters. Count the entire stream even if Chrome only fetches part.
$menuTrack = 'StreamingAssets/Music/Letters-_Day_.mp3'
& $encoder -nostdin -loglevel error -y -i "$source/$menuTrack" -map 0:a:0 -b:a 80k "$release/$menuTrack"
if ($LASTEXITCODE) { throw 'Menu music encoding failed.' }
$musicBudget = (Get-Item "$release/$menuTrack").Length
$initial = Get-ChildItem $release -Recurse -File | Where-Object {
    $_.Name -notlike '*scenes_all*.bundle' -and $_.Extension -ne '.mp3' -and ($_.Extension -ne '.mp4' -or $_.Name -eq 'LoadingScreenFullHD.mp4')
}
$bytes = ($initial | Measure-Object Length -Sum).Sum + $musicBudget
if ($bytes -gt 35000000) { throw "Startup assets exceed 35 MB ($bytes bytes)." }
Add-Type -AssemblyName System.IO.Compression.FileSystem
[IO.Compression.ZipFile]::CreateFromDirectory($release, "$release.zip")
Write-Output "Release written to $release.zip. Verify the actual transfer in a fresh browser session."
