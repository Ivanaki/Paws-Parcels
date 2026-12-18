mergeInto(LibraryManager.library, {
  ParcelsPlayMusic: function (url, volume) {
    var audio = Module.parcelsMusic || (Module.parcelsMusic = new Audio());
    audio.volume = Math.min(1, Math.max(0, volume));
    audio.src = UTF8ToString(url);
    function start() {
      audio.play().catch(function (error) {
        if (error.name === 'NotAllowedError' && Module.parcelsMusic === audio) {
          document.addEventListener('pointerdown', start);
          document.addEventListener('keydown', start);
        } else if (error.name !== 'AbortError') {
          console.warn(error);
        }
      });
    }
    audio.onplaying = audio.cleanup = function () {
      document.removeEventListener('pointerdown', start);
      document.removeEventListener('keydown', start);
    };
    start();
  },
  ParcelsMusicEnded: function () {
    var audio = Module.parcelsMusic;
    return audio && audio.ended ? 1 : 0;
  },
  ParcelsMusicVolume: function (volume) {
    if (Module.parcelsMusic) Module.parcelsMusic.volume = Math.min(1, Math.max(0, volume));
  },
  ParcelsStopMusic: function () {
    var audio = Module.parcelsMusic;
    if (!audio) return;
    Module.parcelsMusic = null;
    audio.cleanup();
    audio.pause();
    audio.removeAttribute('src');
    audio.load();
  }
});
