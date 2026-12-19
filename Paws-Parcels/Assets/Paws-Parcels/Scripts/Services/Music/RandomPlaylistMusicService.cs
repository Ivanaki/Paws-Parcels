using System;
using System.Collections.Generic;
using Paws_Parcels.Scripts.Saves.States;
using R3;
using UnityEngine;
using Zenject;
using Object = UnityEngine.Object;

namespace Services.Music
{
    public abstract class RandomPlaylistMusicService : IInitializable, ITickable, IDisposable
    {
        private readonly SettingsStateProvider _settingsStateProvider;
        private readonly List<AudioClip> _tracks = new();
        private readonly List<int> _trackBag = new();

#if UNITY_WEBGL && !UNITY_EDITOR
        [System.Runtime.InteropServices.DllImport("__Internal")]
        private static extern void ParcelsPlayMusic(string url, float volume);
        [System.Runtime.InteropServices.DllImport("__Internal")]
        private static extern void ParcelsStopMusic();
        [System.Runtime.InteropServices.DllImport("__Internal")]
        private static extern void ParcelsMusicVolume(float volume);
        [System.Runtime.InteropServices.DllImport("__Internal")]
        private static extern int ParcelsMusicEnded();
#else
        private AudioSource _audioSource;
        private GameObject _audioSourceObject;
#endif
        private AudioClip _currentTrack;
        private CompositeDisposable _disposables;

        protected RandomPlaylistMusicService(SettingsStateProvider settingsStateProvider)
        {
            _settingsStateProvider = settingsStateProvider;
        }

        protected abstract IReadOnlyList<AudioClip> Tracks { get; }
        protected abstract string PlayerName { get; }

        public void Initialize()
        {
            _tracks.Clear();
            _trackBag.Clear();

            if (Tracks != null)
            {
                foreach (var track in Tracks)
                {
                    if (track != null)
                    {
                        _tracks.Add(track);
                    }
                }
            }

            if (_tracks.Count == 0)
            {
                return;
            }

#if !UNITY_WEBGL || UNITY_EDITOR
            CreateAudioSource();
#endif
            SubscribeVolume();
            ApplyVolume();
            PlayNextTrack();
        }

        public void Tick()
        {
#if UNITY_WEBGL && !UNITY_EDITOR
            if (_currentTrack != null && ParcelsMusicEnded() != 0)
#else
            if (_audioSource != null && !_audioSource.isPlaying)
#endif
            {
                PlayNextTrack();
            }
        }

        public void Dispose()
        {
            _disposables?.Dispose();
            _disposables = null;

#if UNITY_WEBGL && !UNITY_EDITOR
            if (_currentTrack != null)
                ParcelsStopMusic();
#else
            if (_audioSourceObject != null)
            {
                Object.Destroy(_audioSourceObject);
                _audioSourceObject = null;
                _audioSource = null;
            }
#endif
            _currentTrack = null;
        }

#if !UNITY_WEBGL || UNITY_EDITOR
        private void CreateAudioSource()
        {
            _audioSourceObject = new GameObject(PlayerName);
            _audioSource = _audioSourceObject.AddComponent<AudioSource>();
            _audioSource.playOnAwake = false;
            _audioSource.loop = false;
            _audioSource.spatialBlend = 0f;
        }

#endif
        private void SubscribeVolume()
        {
            _disposables?.Dispose();
            _disposables = new CompositeDisposable();

            _disposables.Add(_settingsStateProvider.SettingsProxy.MasterVolume.Subscribe(_ => ApplyVolume()));
            _disposables.Add(_settingsStateProvider.SettingsProxy.MusicVolume.Subscribe(_ => ApplyVolume()));
        }

        private float Volume => _settingsStateProvider.SettingsProxy.MasterVolume.CurrentValue *
                                _settingsStateProvider.SettingsProxy.MusicVolume.CurrentValue;

        private void ApplyVolume()
        {
#if UNITY_WEBGL && !UNITY_EDITOR
            if (_currentTrack != null)
                ParcelsMusicVolume(Volume);
#else
            if (_audioSource != null)
                _audioSource.volume = Volume;
#endif
        }

        private void PlayNextTrack()
        {
            if (_trackBag.Count == 0)
            {
                RefillTrackBag();
            }

            var bagIndex = UnityEngine.Random.Range(0, _trackBag.Count);
            var trackIndex = _trackBag[bagIndex];
            _trackBag.RemoveAt(bagIndex);

            _currentTrack = _tracks[trackIndex];
#if UNITY_WEBGL && !UNITY_EDITOR
            var url = $"{Application.streamingAssetsPath}/Music/{Uri.EscapeDataString(_currentTrack.name)}.mp3";
            ParcelsPlayMusic(url, Volume);
#else
            _audioSource.clip = _currentTrack;
            _audioSource.Play();
#endif
        }

        private void RefillTrackBag()
        {
            _trackBag.Clear();

            for (var i = 0; i < _tracks.Count; i++)
            {
                if (_tracks.Count > 1 && _currentTrack == _tracks[i])
                {
                    continue;
                }

                _trackBag.Add(i);
            }

            if (_trackBag.Count > 0)
            {
                return;
            }

            for (var i = 0; i < _tracks.Count; i++)
            {
                _trackBag.Add(i);
            }
        }
    }
}
