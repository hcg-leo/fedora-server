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

    document.addEventListener("load", ({ target }) => {
        if (target.matches?.("#slides-container .logo") && target.naturalHeight) target.style.setProperty("--shape", target.naturalWidth / target.naturalHeight);
    }, true);

    const plugin = document.createElement("script");
    plugin.src = "../MediaBar/slideshowpure.js?plugin=1";
    plugin.onload = () => {
        const { STATE, SlideshowManager: bar } = window.slideshowPure;
        const state = STATE.slideshow;
        const start = bar.startTrailer;
        const update = bar.updateCurrentSlide;
        let timer = state.slideInterval;
        let away = false;
        const shaped = new Set();

        const shape = async (id) => {
            const video = state.slideVideoIds[id];
            if (!video || video.startsWith("local:") || shaped.has(id)) return;
            shaped.add(id);
            try {
                const page = encodeURIComponent(`https://www.youtube.com/watch?v=${video}`);
                const { width, height } = await (await fetch(`https://www.youtube.com/oembed?format=json&url=${page}`)).json();
                const ratio = width / height;
                if (ratio > 0 && Math.abs(ratio - 16 / 9) > 0.02) document.getElementById(`trailer-${id}`)?.closest(".slide").style.setProperty("--ratio", ratio);
            } catch {
                shaped.delete(id);
            }
        };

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

        window.addEventListener("keydown", (event) => {
            const step = { ArrowLeft: "prevSlide", ArrowRight: "nextSlide" }[event.key];
            if (!step || event.ctrlKey || event.altKey || event.shiftKey || event.metaKey) return;
            if (away || !state.totalItems || !document.getElementById("slides-container")?.offsetHeight) return;
            if (document.documentElement.classList.contains("layout-tv")) return;
            if (event.target.closest?.("input, textarea, select, [contenteditable], [role=slider], [role=menu], [role=dialog]")) return;
            if (document.querySelector(".dialogContainer .dialog, .MuiModal-root:not([aria-hidden=true])")) return;
            event.preventDefault();
            event.stopImmediatePropagation();
            if (!event.repeat) bar[step]();
        }, true);

        bar.updateCurrentSlide = (...args) => {
            pauseWhenAway();
            return update.apply(bar, args);
        };

        bar.startTrailer = (index, id, resume) => {
            if (state.currentSlideIndex !== index) return;
            shape(id);
            if (state.slideVideoIds[id] && !state.players[id]?.playVideo) setTimeout(bar.startTrailer, 100, index, id, resume);
            else start.call(bar, index, id, resume);
        };
    };
    document.head.append(plugin);
}
