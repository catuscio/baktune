export function resolveLanguage(override: string | null, preferred: string) {
  const language =
    override === "ko" || override === "en" ? override : preferred || "en";
  return { language, locale: /^ko(?:-|$)/i.test(language) ? "ko" : "en" };
}
export let { language, locale } = resolveLanguage(
  window.bakLanguage ?? localStorage.getItem("bak.lang"),
  navigator.languages?.[0] || navigator.language,
);
export function setLocale(next: "ko" | "en") {
  language = next;
  locale = next;
  localStorage.setItem("bak.lang", next);
}
export function choiceLabel(label: string) {
  const pairs = [
    ["원본", "Original"],
    ["지정한 만큼", "Full move"],
    ["절반만", "Half move"],
    ["지정", "Full"],
    ["절반", "Half"],
  ];
  for (const [ko, en] of pairs) {
    const [src, dest] = locale === "ko" ? [en, ko] : [ko, en];
    if (
      label === src ||
      (label.startsWith(src + " ") && /^[-+]/.test(label.slice(src.length + 1)))
    )
      return dest + label.slice(src.length);
  }
  return label;
}
