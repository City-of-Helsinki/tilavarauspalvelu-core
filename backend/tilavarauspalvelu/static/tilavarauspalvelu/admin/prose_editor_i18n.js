(() => {
    const translate = (message) => window.gettext?.(message) ?? message;

    const translateElement = (element) => {
        for (const attribute of ["title", "aria-label"]) {
            const value = element.getAttribute(attribute);
            if (value) {
                const translated = translate(value);
                if (translated !== value) {
                    element.setAttribute(attribute, translated);
                }
            }
        }

        if (!element.classList.contains("material-icons")) {
            for (const child of element.childNodes) {
                if (child.nodeType === Node.TEXT_NODE) {
                    const text = child.textContent;
                    const value = text.trim();
                    if (!value) {
                        continue;
                    }

                    const translated = translate(value);
                    if (translated !== value) {
                        child.textContent = text.replace(value, translated);
                    }
                }
            }
        }
    };

    const translateWithin = (root) => {
        if (!(root instanceof Element)) {
            return;
        }

        translateElement(root);
        root.querySelectorAll("*").forEach(translateElement);
    };

    const translationScopeSelector = ".prose-menubar, .prose-editor-dialog";

    const translateAddedNode = (node) => {
        if (!(node instanceof Element)) {
            return;
        }

        if (node.matches(translationScopeSelector) || node.closest(translationScopeSelector)) {
            translateWithin(node);
            return;
        }

        node.querySelectorAll(translationScopeSelector).forEach(translateWithin);
    };

    const observeEditorContent = () => {
        document.querySelectorAll(translationScopeSelector).forEach(translateWithin);

        const observer = new MutationObserver((records) => {
            for (const record of records) {
                record.addedNodes.forEach(translateAddedNode);
            }
        });

        observer.observe(document.body, { childList: true, subtree: true });
    };

    if (document.readyState === "loading") {
        document.addEventListener("DOMContentLoaded", observeEditorContent, { once: true });
    } else {
        observeEditorContent();
    }
})();
