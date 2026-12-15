// (c) 2014-2026 Andreas Motl <andreas.motl@ip-tools.org>
// Twitter Bootstrap
require('bootstrap/dist/css/bootstrap.css');
const bootstrap = require('bootstrap/dist/js/bootstrap.js');

// Bootstrap 5 does not ship jQuery plugins anymore. Expose the global namespace
// to the application code, just like jQuery and the other vendored libraries.
window.bootstrap = bootstrap;

// Glyphicons from Bootstrap 3
require('@neos21/bootstrap3-glyphicons');

module.exports = bootstrap;
