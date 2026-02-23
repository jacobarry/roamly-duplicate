const path = require('path');

module.exports = {
  content: [
    path.join(__dirname, './templates/**/*.html'), // ✅ Base templates
    path.join(__dirname, './home/templates/**/*.html'), // ✅ Home templates
    path.join(__dirname, './reviews/templates/**/*.html'), // ✅ Reviews templates
    path.join(__dirname, './admin_dashboard/templates/**/*.html'), // ✅ Admin templates
    path.join(__dirname, './static/**/*.css'), // ✅ Static files
  ],
  safelist: ['text-blue-500', 'bg-red-200', 'font-bold'],
  theme: {
    extend: {},
  },
  plugins: [],
};

module.exports = {
  content: [
    './templates/**/*.html',
    './static/**/*.css',
  ],
  theme: {
    extend: {},
  },
  plugins: [],
}

