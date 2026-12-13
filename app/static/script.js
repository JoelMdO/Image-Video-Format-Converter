document.addEventListener("DOMContentLoaded", () => {
  const buttons = document.querySelectorAll(".menu-toggle button");
  if (!buttons.length) return;

  const modeInput = document.querySelector("#upload-mode");
  const fileInput = modeInput.form.elements.file;
  const gifProgress = document.querySelector("#gif-progress");
  modeInput.form.addEventListener("submit", () => {
    if (modeInput.value === "gif-optimize" && fileInput.files.length > 0) {
      gifProgress.hidden = false;
    }
  });
  buttons.forEach((btn) => {
    btn.addEventListener("click", (e) => {
      // remove active from all
      buttons.forEach((b) => b.classList.remove("active"));
      // add active to clicked
      btn.classList.add("active");
      const gifMode = btn.classList.contains("button-gif");
      modeInput.value = gifMode ? "gif-optimize" : "";
      if (gifMode) {
        fileInput.accept = ".gif,image/gif";
      } else {
        fileInput.removeAttribute("accept");
      }
    });
  });
  // Changed by Codex | 2026-12-13
  // Reason: Submit GIF mode with the selected file.
  // Impact: The upload works independently of the timing of the toggle request.
});
