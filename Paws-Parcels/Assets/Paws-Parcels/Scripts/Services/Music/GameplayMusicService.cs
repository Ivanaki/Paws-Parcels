using System.Collections.Generic;
using Paws_Parcels.Scripts.Saves.States;
using UnityEngine;

namespace Services.Music
{
    public class GameplayMusicService : RandomPlaylistMusicService
    {
        private readonly AudioClip[] _tracks;

        public GameplayMusicService(
            SettingsStateProvider settingsStateProvider,
            AudioClip[] tracks) : base(settingsStateProvider)
        {
            _tracks = tracks;
        }

        protected override IReadOnlyList<AudioClip> Tracks => _tracks;
        protected override string PlayerName => "[GAMEPLAY MUSIC]";
    }
}
