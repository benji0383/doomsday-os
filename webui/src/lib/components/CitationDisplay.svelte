<script lang="ts">
	import type { Citation } from '$lib/types';
	import { health } from '$lib/stores';

	interface Props {
		citations: Citation[];
	}

	let { citations }: Props = $props();

	// Generate a Kiwix link for a citation
	function getKiwixLink(citation: Citation): string {
		// Get Kiwix URL from health check (defaults to localhost:8080)
		// The Kiwix server URL might be different in production
		const kiwixUrl = 'http://localhost:8080';
		// Kiwix paths are like /wikipedia_en_medicine_maxi/A/Article_Name
		return `${kiwixUrl}/${citation.book}/${citation.path}`;
	}

	// Format citation for display
	function formatCitation(citation: Citation): string {
		if (citation.section) {
			return `${citation.title} § ${citation.section}`;
		}
		return citation.title;
	}
</script>

{#if citations.length > 0}
	<div class="mt-3 pt-3 border-t border-gray-200 dark:border-gray-700">
		<div class="text-xs font-semibold text-gray-500 dark:text-gray-400 mb-2 flex items-center gap-1">
			<svg xmlns="http://www.w3.org/2000/svg" class="h-3.5 w-3.5" viewBox="0 0 20 20" fill="currentColor">
				<path d="M9 4.804A7.968 7.968 0 005.5 4c-1.255 0-2.443.29-3.5.804v10A7.969 7.969 0 015.5 14c1.669 0 3.218.51 4.5 1.385A7.962 7.962 0 0114.5 14c1.255 0 2.443.29 3.5.804v-10A7.968 7.968 0 0014.5 4c-1.255 0-2.443.29-3.5.804V12a1 1 0 11-2 0V4.804z" />
			</svg>
			Sources ({citations.length})
		</div>
		<ul class="space-y-1">
			{#each citations as citation, idx}
				<li class="text-xs">
					<a
						href={getKiwixLink(citation)}
						target="_blank"
						rel="noopener noreferrer"
						class="inline-flex items-center gap-1 text-blue-600 dark:text-blue-400 hover:text-blue-800 dark:hover:text-blue-300 hover:underline"
					>
						<span class="inline-flex items-center justify-center w-4 h-4 rounded-full bg-blue-100 dark:bg-blue-900 text-blue-700 dark:text-blue-300 text-[10px] font-semibold">
							{idx + 1}
						</span>
						<span class="truncate max-w-xs" title={formatCitation(citation)}>
							{formatCitation(citation)}
						</span>
						<svg xmlns="http://www.w3.org/2000/svg" class="h-3 w-3 flex-shrink-0" viewBox="0 0 20 20" fill="currentColor">
							<path d="M11 3a1 1 0 100 2h2.586l-6.293 6.293a1 1 0 101.414 1.414L15 6.414V9a1 1 0 102 0V4a1 1 0 00-1-1h-5z" />
							<path d="M5 5a2 2 0 00-2 2v8a2 2 0 002 2h8a2 2 0 002-2v-3a1 1 0 10-2 0v3H5V7h3a1 1 0 000-2H5z" />
						</svg>
					</a>
					<span class="text-gray-400 dark:text-gray-500 ml-1">
						({citation.book})
					</span>
				</li>
			{/each}
		</ul>
	</div>
{/if}
