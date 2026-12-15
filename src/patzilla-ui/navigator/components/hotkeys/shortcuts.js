// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
'use strict';

// Render textual keyboard shortcuts like "CTRL + RETURN" as <kbd> elements.
//
// This replaces the KeyBoarder library. The shortcut vocabulary and rendered
// markup are adapted from KeyBoarder (c) 2011 L. Sauer, MIT license.
// https://github.com/lsauer/KeyBoarder
//
// Only the combination syntax used on the hotkeys help page is supported, and
// text inside existing <kbd> elements is left untouched.

const KEYS = [
    'BACKSPACE',
    'BCKSP',
    'PAGEDOWN',
    'PAGEUP',
    'RETURN',
    'ENTER',
    'INSERT',
    'DELETE',
    'DEL',
    'SHIFT',
    'CTRL',
    'STRG',
    'META',
    'SPACE',
    'HOME',
    'DOWN',
    'LEFT',
    'RIGHT',
    'TAB',
    'ESC',
    'ALT',
    'WIN',
    'UP',
    'F\\d{1,2}',
    '[A-Z0-9]',
];

const KEY_PATTERN = `(?:${KEYS.join('|')})`;
const SHORTCUT_PATTERN = new RegExp(
    `(\\b${KEY_PATTERN}(?:\\s*\\+\\s*${KEY_PATTERN})+\\b)`,
    'g'
);

function createKeyElement(key) {
    const element = document.createElement('kbd');
    element.className = `kbKey kb${key}`;
    element.textContent = key;
    return element;
}

function createConcatElement() {
    const element = document.createElement('b');
    element.className = 'kbConcat';
    element.textContent = '+';
    return element;
}

export function renderShortcuts(root) {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const textNodes = [];

    while (walker.nextNode()) {
        const node = walker.currentNode;
        if (node.parentElement.closest('kbd, code, pre, script, style')) {
            continue;
        }
        SHORTCUT_PATTERN.lastIndex = 0;
        if (SHORTCUT_PATTERN.test(node.nodeValue)) {
            textNodes.push(node);
        }
    }

    for (const node of textNodes) {
        const parts = node.nodeValue.split(SHORTCUT_PATTERN);
        if (parts.length === 1) {
            continue;
        }

        const fragment = document.createDocumentFragment();
        parts.forEach((part, index) => {
            if (index % 2 === 1) {
                part.split(/\s*\+\s*/).forEach((key, keyIndex) => {
                    if (keyIndex > 0) {
                        fragment.append(createConcatElement());
                    }
                    fragment.append(createKeyElement(key));
                });
            } else if (part) {
                fragment.append(document.createTextNode(part));
            }
        });
        node.replaceWith(fragment);
    }
}
