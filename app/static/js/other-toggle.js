/*
 * Muestra la caja "¿Cuál?" cuando una lista desplegable vale "otro".
 * Sin JavaScript, la caja se muestra/oculta al recargar el formulario y el
 * servidor valida que el texto exista cuando se elige "Otro".
 */
(function () {
    "use strict";

    document.querySelectorAll("[data-other-toggle]").forEach(function (select) {
        const group = document.getElementById(select.dataset.otherToggle);
        if (!group) {
            return;
        }
        const input = group.querySelector("input, textarea");

        function sync() {
            const isOther = select.value === "otro";
            group.hidden = !isOther;
            if (input) {
                input.required = isOther;
                if (!isOther) {
                    input.value = "";
                }
            }
        }

        select.addEventListener("change", function () {
            sync();
            if (select.value === "otro" && input) {
                input.focus();
            }
        });
        sync();
    });
})();
