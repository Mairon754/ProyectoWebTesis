/*
 * Mejoras progresivas del acceso y de la gestión de la encuesta.
 * - Botón «Mostrar/Ocultar» contraseña.
 * - Confirmación antes de eliminar o desactivar un registro.
 * Sin JavaScript todo sigue funcionando (el servidor valida cada acción).
 */
(function () {
    "use strict";

    document.querySelectorAll("[data-password-toggle]").forEach(function (button) {
        const input = document.getElementById(button.dataset.passwordToggle);
        if (!input) {
            return;
        }
        button.hidden = false;
        button.addEventListener("click", function () {
            const show = input.type === "password";
            input.type = show ? "text" : "password";
            button.textContent = show ? "Ocultar" : "Mostrar";
            button.setAttribute("aria-pressed", String(show));
            input.focus();
        });
    });

    document.querySelectorAll("form[data-confirm]").forEach(function (form) {
        form.addEventListener("submit", function (event) {
            if (!window.confirm(form.dataset.confirm)) {
                event.preventDefault();
            }
        });
    });
}());
