document.getElementById("getStartedBtn")?.addEventListener("click", () => {
  chrome.runtime.openOptionsPage();
  window.close();
});

document.getElementById("skipBtn")?.addEventListener("click", () => {
  window.close();
});
