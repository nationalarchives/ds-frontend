import Cookies from "@nationalarchives/cookies";
import { initAll } from "@nationalarchives/frontend/nationalarchives/all.mjs";

initAll();

const cookies = new Cookies();
window.TNAFrontendCookies = cookies;

const setTheme = (theme) => {
  if (theme === "light") {
    document.documentElement.classList.remove(
      "tna-template--dark-theme",
      "tna-template--system-theme",
    );
  } else if (theme === "dark") {
    document.documentElement.classList.remove("tna-template--system-theme");
    document.documentElement.classList.add(`tna-template--dark-theme`);
  } else {
    document.documentElement.classList.remove("tna-template--dark-theme");
    document.documentElement.classList.add(`tna-template--system-theme`);
  }
};

const updateThemeFromCookie = () => {
  if (cookies.exists("theme")) {
    setTheme(cookies.get("theme"));
  } else {
    setTheme("system");
  }
};

if (cookies.preference("settings")) {
  updateThemeFromCookie();
}

cookies.on("changePreference", (preferences) => {
  if (Object.hasOwn(preferences, "settings")) {
    if (preferences.settings) {
      updateThemeFromCookie();
    } else {
      cookies.delete("theme");
      cookies.delete("dismissed_notifications");
    }
  }
});

window.matchMedia("print").addEventListener("change", (evt) => {
  if (evt.matches) {
    document
      .querySelectorAll(
        "img[loading=lazy], iframe[loading=lazy], video[loading=lazy]",
      )
      .forEach(($element) => {
        $element.removeAttribute("loading");
      });
  }
});
