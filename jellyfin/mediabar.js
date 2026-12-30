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
        let timer = state.slideInterval;
        const fit = new ResizeObserver((logos) => {
            for (const { target } of logos) {
                if (target.offsetWidth) target.closest(".slide")?.style.setProperty("--split", `${84 + Math.max(target.offsetWidth, 180)}px`);
            }
        });

        Object.defineProperty(state, "slideInterval", {
            get: () => timer,
            set: (next) => {
                if (next || !state.hasInitialized) timer = next;
            },
        });

        bar.startTrailer = (index, id, resume) => {
            if (state.currentSlideIndex !== index) return;
            document.querySelectorAll("#slides-container .logo").forEach((logo) => fit.observe(logo));
            if (state.slideVideoIds[id] && !state.players[id]?.playVideo) setTimeout(bar.startTrailer, 100, index, id, resume);
            else start.call(bar, index, id, resume);
        };
    };
    document.head.append(plugin);
}
