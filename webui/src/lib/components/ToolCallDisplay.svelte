<script lang="ts">
	import type { ToolCall, ToolResult } from '$lib/types';

	interface Props {
		toolCalls: ToolCall[];
		toolResults?: ToolResult[];
		collapsed?: boolean;
	}

	let { toolCalls, toolResults = [], collapsed = true }: Props = $props();

	// Use $derived to react to changes in collapsed prop
	let isExpanded = $state(false);
	$effect(() => {
		isExpanded = !collapsed;
	});

	function getToolIcon(toolName: string): string {
		// Return an icon based on tool type
		if (toolName.startsWith('kiwix')) return '📚';
		if (toolName === 'calculator') return '🔢';
		return '🔧';
	}

	function getResultForTool(toolCallId: string): string | undefined {
		const result = toolResults.find((r) => r.tool_call_id === toolCallId);
		return result?.result;
	}

	function formatToolName(name: string): string {
		// Convert kiwix_search to "Kiwix Search"
		return name
			.split('_')
			.map((word) => word.charAt(0).toUpperCase() + word.slice(1))
			.join(' ');
	}

	function formatArguments(args: Record<string, unknown>): string {
		// Format arguments nicely
		const entries = Object.entries(args);
		if (entries.length === 0) return 'No arguments';
		return entries
			.map(([key, value]) => {
				const displayValue =
					typeof value === 'string'
						? value.length > 50
							? value.slice(0, 50) + '...'
							: value
						: JSON.stringify(value);
				return `${key}: ${displayValue}`;
			})
			.join(', ');
	}

	function truncateResult(result: string | undefined, maxLength = 200): string {
		if (!result) return 'Pending...';
		if (result.length <= maxLength) return result;
		return result.slice(0, maxLength) + '...';
	}
</script>

{#if toolCalls.length > 0}
	<div class="mt-2 border-t border-gray-200 dark:border-gray-700 pt-2">
		<!-- Header with toggle -->
		<button
			onclick={() => (isExpanded = !isExpanded)}
			class="flex items-center gap-2 text-xs font-medium text-gray-600 dark:text-gray-400 hover:text-gray-800 dark:hover:text-gray-200 transition-colors w-full"
		>
			<svg
				class="w-4 h-4 transform transition-transform {isExpanded ? 'rotate-90' : ''}"
				fill="none"
				stroke="currentColor"
				viewBox="0 0 24 24"
			>
				<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
			</svg>
			<span class="flex items-center gap-1">
				<span>🔧</span>
				<span>
					{toolCalls.length} tool call{toolCalls.length !== 1 ? 's' : ''}
				</span>
			</span>
		</button>

		<!-- Expanded tool call details -->
		{#if isExpanded}
			<div class="mt-2 space-y-2">
				{#each toolCalls as toolCall, index (toolCall.id)}
					{@const result = getResultForTool(toolCall.id)}
					<div
						class="bg-gray-50 dark:bg-gray-900 rounded-lg p-3 border border-gray-200 dark:border-gray-700"
					>
						<!-- Tool header -->
						<div class="flex items-center gap-2 mb-2">
							<span class="text-sm">{getToolIcon(toolCall.name)}</span>
							<span class="font-medium text-sm text-gray-800 dark:text-gray-200">
								{formatToolName(toolCall.name)}
							</span>
							{#if result}
								<span
									class="ml-auto px-2 py-0.5 text-xs rounded-full bg-green-100 dark:bg-green-900 text-green-800 dark:text-green-200"
								>
									Complete
								</span>
							{:else}
								<span
									class="ml-auto px-2 py-0.5 text-xs rounded-full bg-yellow-100 dark:bg-yellow-900 text-yellow-800 dark:text-yellow-200"
								>
									Running...
								</span>
							{/if}
						</div>

						<!-- Arguments -->
						<div class="text-xs text-gray-600 dark:text-gray-400 mb-2">
							<span class="font-medium">Args:</span>
							<code class="ml-1 font-mono">{formatArguments(toolCall.arguments)}</code>
						</div>

						<!-- Result (if available) -->
						{#if result}
							<details class="text-xs">
								<summary
									class="cursor-pointer font-medium text-gray-600 dark:text-gray-400 hover:text-gray-800 dark:hover:text-gray-200"
								>
									Result
								</summary>
								<pre
									class="mt-1 p-2 bg-gray-100 dark:bg-gray-800 rounded text-gray-700 dark:text-gray-300 overflow-x-auto whitespace-pre-wrap text-xs max-h-48 overflow-y-auto">{result}</pre>
							</details>
						{/if}
					</div>
				{/each}
			</div>
		{/if}
	</div>
{/if}
