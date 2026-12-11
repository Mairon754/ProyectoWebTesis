/*
 * Giro por pasos del prisma RIASEC de la portada.
 * Se hace con JavaScript para que funcione aunque el sistema tenga las
 * animaciones reducidas (Windows: "Efectos de animación" desactivados),
 * que en CSS dejan el prisma quieto. Se detiene en cada cara R, I, A, S, E, C.
 */
(function () {
    "use strict";

    var body = document.querySelector(".prism3d__body");
    if (!body) {
        return;
    }

    var reduced = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var HOLD = reduced ? 3600 : 2160;   // ms detenido en cada cara
    var TURN = reduced ? 1400 : 840;    // ms girando hacia la siguiente
    var STEP = HOLD + TURN;
    var paused = false;
    var pausedAt = 0;
    var offset = 0;
    var start = null;

    function ease(t) {
        return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
    }

    function frame(now) {
        if (start === null) {
            start = now;
        }
        if (!paused) {
            var elapsed = now - start - offset;
            var index = Math.floor(elapsed / STEP);
            var within = elapsed - index * STEP;
            var progress = within <= HOLD ? 0 : ease((within - HOLD) / TURN);
            var angle = -60 * ((index % 6) + progress);
            body.style.transform = "rotateY(" + angle.toFixed(2) + "deg)";
        }
        window.requestAnimationFrame(frame);
    }

    var scene = body.closest(".scene-center");
    if (scene) {
        scene.addEventListener("mouseenter", function () {
            paused = true;
            pausedAt = performance.now();
        });
        scene.addEventListener("mouseleave", function () {
            if (paused) {
                offset += performance.now() - pausedAt;
            }
            paused = false;
        });
    }

    body.classList.add("is-js-spin");
    window.requestAnimationFrame(frame);
})();
