// -*- coding: utf-8 -*-
// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Configure browser coverage collection and the resulting LCOV report.
const fs = require('fs');
const path = require('path');
const babel = require('@babel/core');

const projectRoot = path.resolve(__dirname, '..', '..');
const assetsDir = path.resolve(
  projectRoot,
  'src',
  'patzilla',
  'navigator',
  'static',
  'assets'
);

// Normalize webpack module paths and untested files to repository-relative paths.
function normalizeSourcePath(filePath) {
  const normalized = filePath.replace(/\\/g, '/');
  const marker = 'src/patzilla-ui/';
  const index = normalized.indexOf(marker);
  return index === -1 ? normalized : normalized.slice(index);
}

// Parse TypeScript and JSX files that no UI test loads, so they still count as
// uncovered instead of disappearing from the report.
async function transformUntestedSource(entry) {
  if (!/\.(ts|tsx)$/.test(entry.url)) {
    return;
  }
  const result = babel.transformSync(entry.source, {
    filename: entry.url,
    presets: ['@babel/preset-typescript', '@babel/preset-react'],
    sourceMaps: true,
    babelrc: false,
    configFile: false,
  });
  entry.source = result.code;
  // Babel emits only basenames for transformed files. Use the full source URL
  // so MCR can apply the source filter and normalize the report path.
  entry.sourceMap = {
    ...result.map,
    sources: [entry.url],
  };
}

module.exports = {
  name: 'PatZilla UI',
  outputDir: path.resolve(projectRoot, '.coverage-reports', 'js'),
  reports: ['v8', 'lcovonly'],
  logging: process.env.MCR_LOGGING || 'info',

  // Only the application bundles contain first-party source code.
  entryFilter: (entry) =>
    /\/static\/assets\/[^/]+\.bundle\.js(?:\?|$)/.test(entry.url),

  // Exclude dependencies, vendored widgets, non-JavaScript sources, and
  // generated/minified code.
  sourceFilter: (sourcePath) => {
    const normalized = sourcePath.replace(/\\/g, '/');
    if (
      /(^|\/)node_modules\//.test(normalized) ||
      /(^|\/)src\/patzilla-ui\/vendor\//.test(normalized) ||
      normalized.endsWith('.min.js')
    ) {
      return false;
    }
    return /(^|\/)src\/patzilla-ui\/.*\.(js|jsx|ts|tsx)$/.test(normalized);
  },

  // Map webpack's virtual module paths back to repository-relative paths.
  sourcePath: normalizeSourcePath,

  // Include all first-party files, including ones the UI tests never load.
  all: {
    dir: path.resolve(projectRoot, 'src', 'patzilla-ui'),
    filter: (filePath) => {
      const normalized = filePath.replace(/\\/g, '/');
      if (
        /(^|\/)vendor\//.test(normalized) ||
        normalized.endsWith('.min.js')
      ) {
        return false;
      }
      return /\.(js|jsx|ts|tsx)$/.test(normalized);
    },
    transformer: transformUntestedSource,
  },

  // Read source maps from the local build instead of relying on the test server.
  sourceMapResolver: async (url, defaultResolver) => {
    const pathname = new URL(url, 'http://localhost').pathname;
    const filename = path.basename(pathname);
    if (filename.endsWith('.js.map')) {
      try {
        return await fs.promises.readFile(path.join(assetsDir, filename), 'utf8');
      } catch (error) {
        // Fall back to the default resolver for files outside the build.
      }
    }
    return defaultResolver(url);
  },

  // Each worker writes into the shared cache. The global setup cleans it once.
  cleanCache: false,
};
