{
    const settings = {
        layout: "classic",
        enableTrailers: true,
        trailerStartDelayMs: 0,
        pauseOnHover: false,
        slideAnimationEnabled: false,
        fadeTransitionDuration: 0,
        maxItems: 12,
        maxDots: 1,
        shuffleInterval: 10000,
    };
    window.SlideshowConfig = { ...settings, lock: Object.keys(settings) };

    const plugin = document.createElement("script");
    plugin.src = "../MediaBar/slideshowpure.js?plugin=1";
    plugin.onload = () => {
        const { STATE, SlideshowManager: bar } = window.slideshowPure;
        const state = STATE.slideshow;
        const start = bar.startTrailer;
        const update = bar.updateCurrentSlide;
        let timer = state.slideInterval;
        let away = false;

        Object.defineProperty(state, "slideInterval", {
            get: () => timer,
            set: (next) => {
                if (next || !state.hasInitialized) timer = next;
            },
        });

        const pauseWhenAway = () => {
            if (!document.getElementById("slides-container")?.offsetHeight) return;
            const scrolled = window.scrollY > window.innerHeight / 2;
            if (scrolled === away) return;
            away = scrolled;
            if (state.isPaused !== away) bar.togglePause();
        };
        window.addEventListener("scroll", pauseWhenAway, { passive: true });

        bar.updateCurrentSlide = (...args) => {
            pauseWhenAway();
            return update.apply(bar, args);
        };

        bar.startTrailer = (index, id, resume) => {
            if (state.currentSlideIndex !== index) return;
            if (state.slideVideoIds[id] && !state.players[id]?.playVideo) setTimeout(bar.startTrailer, 100, index, id, resume);
            else start.call(bar, index, id, resume);
        };
    };
    document.head.append(plugin);
}
