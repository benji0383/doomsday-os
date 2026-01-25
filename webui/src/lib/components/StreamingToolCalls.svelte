<script lang="ts">
	/**
	 * Component for displaying tool calls in progress during streaming.
	 * Shows a live view of tools being called by the agent.
	 */

	interface ActiveToolCall {
		name: string;
		arguments: Record<string, unknown>;
		result?: string;
		success?: boolean;
		status: 'calling' | 'complete';
	}

	interface Props {
		toolCalls: ActiveToolCall[];
	}

	let { toolCalls }: Props = $props();

	function getToolIcon(toolName: string): string {
		if (toolName.startsWith('kiwix')) return '📚';
		if (toolName === 'calculator') return '🔢';
		return '🔧';
	}

	function formatToolName(name: string): string {
		return name
			.split('_')
			.map((word) => word.charAt(0).toUpperCase() + word.slice(1))
			.join(' ');
	}

	function formatArgs(args: Record<string, unknown>): string {
		const entries = Object.entries(args);
		if (entries.length === 0) return '';
		// Show just the key values briefly
		return entries
			.map(([key, value]) => {
				const v = typeof value === 'string' ? (value.length > 30 ? value.slice(0, 30) + '...' : value) : JSON.stringify(value);
				return `${key}="${v}"`;
			})
			.slice(0, 2)
			.join(', ');
	}
</script>

{#if toolCalls.length > 0}
	<div class="flex justify-start mb-2">
		<div class="max-w-[80%] rounded-lg px-4 py-3 bg-amber-50 dark:bg-amber-950 border border-amber-200 dark:border-amber-800">
			<div class="text-xs font-semibold mb-2 text-amber-700 dark:text-amber-300 flex items-center gap-2">
				{#if toolCalls.some(t => t.status === 'calling')}
					<svg class="animate-spin h-3 w-3" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
						<circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
						<path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
					</svg>
					<span>Using tools...</span>
				{:else}
					<span>Tools used:</span>
				{/if}
			</div>
			<div class="space-y-1.5">
				{#each toolCalls as tool, index (index)}
					<div class="flex items-center gap-2 text-xs">
						<span>{getToolIcon(tool.name)}</span>
						<span class="font-medium text-amber-800 dark:text-amber-200">{formatToolName(tool.name)}</span>
						{#if tool.status === 'complete'}
							{#if tool.success !== false}
								<span class="text-green-600 dark:text-green-400">✓</span>
							{:else}
								<span class="text-red-600 dark:text-red-400">✗</span>
							{/if}
						{:else}
							<span class="text-amber-600 dark:text-amber-400 animate-pulse">...</span>
						{/if}
					</div>
					{#if tool.arguments && Object.keys(tool.arguments).length > 0}
						<div class="ml-6 text-xs text-amber-600 dark:text-amber-400 font-mono truncate">
							{formatArgs(tool.arguments)}
						</div>
					{/if}
					{#if tool.status === 'complete' && tool.result}
						<div class="ml-6 text-xs text-amber-600 dark:text-amber-400 truncate max-w-sm" title={tool.result}>
							→ {tool.result.slice(0, 80)}{tool.result.length > 80 ? '...' : ''}
						</div>
					{/if}
				{/each}
			</div>
		</div>
	</div>
{/if}
