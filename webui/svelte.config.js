import adapter from '@sveltejs/adapter-static';

/** @type {import('@sveltejs/kit').Config} */
const config = {
	kit: {
		// Use static adapter for production builds
		// This generates static HTML/JS/CSS that can be served by any web server
		adapter: adapter({
			// Output directory for the build
			pages: 'build',
			assets: 'build',
			// Fallback page for SPA routing
			fallback: 'index.html',
			// Precompress with gzip and brotli
			precompress: false,
			// Strict mode for prerendering
			strict: true
		})
	}
};

export default config;
