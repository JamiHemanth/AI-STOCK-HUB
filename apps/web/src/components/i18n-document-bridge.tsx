"use client";

import { useEffect } from "react";
import { translateUiText } from "@/lib/i18n";
import { useUiStore } from "@/store/ui";

const translatedText = new WeakMap<Text, string>();
const sourceText = new WeakMap<Text, string>();
const translatedAttributes = new WeakMap<Element, Map<string, string>>();
const sourceAttributes = new WeakMap<Element, Map<string, string>>();
const localizedAttributes = ["aria-label", "title", "placeholder"] as const;

function localizeTextNode(node: Text, language: "en" | "hi" | "te") {
  const current = node.nodeValue ?? "";
  const previousTranslation = translatedText.get(node);
  if (!sourceText.has(node) || (previousTranslation !== undefined && current !== previousTranslation)) {
    sourceText.set(node, current);
  }
  const source = sourceText.get(node) ?? current;
  const next = translateUiText(language, source);
  translatedText.set(node, next);
  if (current !== next) node.nodeValue = next;
}

function localizeElement(element: Element, language: "en" | "hi" | "te") {
  let sources = sourceAttributes.get(element);
  let rendered = translatedAttributes.get(element);
  if (!sources) {
    sources = new Map();
    sourceAttributes.set(element, sources);
  }
  if (!rendered) {
    rendered = new Map();
    translatedAttributes.set(element, rendered);
  }
  for (const attribute of localizedAttributes) {
    const current = element.getAttribute(attribute);
    if (current === null) continue;
    if (!sources.has(attribute) || current !== rendered.get(attribute)) {
      sources.set(attribute, current);
    }
    const next = translateUiText(language, sources.get(attribute) ?? current);
    rendered.set(attribute, next);
    if (current !== next) element.setAttribute(attribute, next);
  }
}

function localizeTree(root: Node, language: "en" | "hi" | "te") {
  if (root instanceof Text) localizeTextNode(root, language);
  if (root instanceof Element) localizeElement(root, language);
  const walker = document.createTreeWalker(
    root,
    NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT,
  );
  let node = walker.nextNode();
  while (node) {
    if (node instanceof Text) localizeTextNode(node, language);
    if (node instanceof Element) localizeElement(node, language);
    node = walker.nextNode();
  }
}

export function I18nDocumentBridge() {
  const language = useUiStore((state) => state.language);

  useEffect(() => {
    document.documentElement.lang = language;
    localizeTree(document.body, language);
    const observer = new MutationObserver((mutations) => {
      for (const mutation of mutations) {
        if (mutation.type === "characterData") {
          localizeTree(mutation.target, language);
          continue;
        }
        if (mutation.type === "attributes" && mutation.target instanceof Element) {
          localizeElement(mutation.target, language);
          continue;
        }
        mutation.addedNodes.forEach((node) => localizeTree(node, language));
      }
    });
    observer.observe(document.body, {
      subtree: true,
      childList: true,
      characterData: true,
      attributes: true,
      attributeFilter: [...localizedAttributes],
    });
    return () => observer.disconnect();
  }, [language]);

  return null;
}
