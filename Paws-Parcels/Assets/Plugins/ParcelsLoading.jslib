mergeInto(LibraryManager.library, {
  ParcelsLoadingVideo: function (visible) {
    var video = document.getElementById('loading-video');
    if (!video || video.error) return 0;
    if (visible && video.hidden) {
      video.hidden = false;
      video.muted = true;
      if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
        video.play().catch(function (error) {
          if (error.name !== 'AbortError') console.warn(error);
        });
      }
    } else if (!visible) {
      video.pause();
      video.hidden = true;
    }
    return 1;
  }
});
