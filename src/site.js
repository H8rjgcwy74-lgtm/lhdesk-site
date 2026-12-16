/* Legacy single-page URL compatibility: the site is now static per-language pages. */
(function () {
  try {
    var path = location.pathname;
    var params = new URLSearchParams(location.search);
    var lang = params.get("lang");
    var hash = location.hash;
    var isEn = path === "/en/" || path.indexOf("/en/") === 0;
    var isVer = path.indexOf("v1.0.5") !== -1;
    if (lang === "en" || lang === "zh") {
      var wantEn = lang === "en";
      if (wantEn !== isEn) {
        location.replace((wantEn ? "/en/" : "/") + (isVer ? "v1.0.5/" : "") + (hash || ""));
        return;
      }
      params.delete("lang");
      var q = params.toString();
      history.replaceState(null, "", path + (q ? "?" + q : "") + (hash || ""));
    }
    if (hash === "#beta" || hash === "#v1.0.5" || hash === "#page-beta") {
      location.replace((isEn ? "/en/" : "/") + "v1.0.5/");
    }
  } catch (e) {}
})();
