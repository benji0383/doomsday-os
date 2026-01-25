<script lang="ts">
	import type { Message } from '$lib/types';
	import ToolCallDisplay from './ToolCallDisplay.svelte';
	import CitationDisplay from './CitationDisplay.svelte';

	interface Props {
		message: Message;
	}

	let { message }: Props = $props();

	const isUser = $derived(message.role === 'user');
	const isAssistant = $derived(message.role === 'assistant');
	const isSystem = $derived(message.role === 'system');
	const isTool = $derived(message.role === 'tool');

	function formatTime(timestamp: string): string {
		const date = new Date(timestamp);
		return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
	}
</script>

<div class="flex {isUser ? 'justify-end' : 'justify-start'} mb-4">
	<div
		class="max-w-[80%] rounded-lg px-4 py-3 {isUser
			? 'bg-blue-600 text-white'
			: isAssistant
				? 'bg-gray-100 dark:bg-gray-800 text-gray-900 dark:text-gray-100'
				: isSystem
					? 'bg-yellow-100 dark:bg-yellow-900 text-yellow-900 dark:text-yellow-100 border border-yellow-300 dark:border-yellow-700'
					: 'bg-purple-100 dark:bg-purple-900 text-purple-900 dark:text-purple-100 border border-purple-300 dark:border-purple-700'}"
	>
		<!-- Role indicator for non-user messages -->
		{#if !isUser}
			<div class="text-xs font-semibold mb-1 opacity-70">
				{#if isAssistant}
					Assistant
				{:else if isSystem}
					System
				{:else if isTool}
					Tool Result
				{/if}
			</div>
		{/if}

		<!-- Message content -->
		<div class="prose prose-sm dark:prose-invert max-w-none whitespace-pre-wrap">
			{message.content}
		</div>

		<!-- Tool calls if present (using collapsible component) -->
		{#if message.tool_calls && message.tool_calls.length > 0}
			<ToolCallDisplay
				toolCalls={message.tool_calls}
				toolResults={message.tool_results}
				collapsed={true}
			/>
		{/if}

		<!-- Citations if present -->
		{#if message.citations && message.citations.length > 0}
			<CitationDisplay citations={message.citations} />
		{/if}

		<!-- Timestamp -->
		<div class="text-xs mt-2 opacity-50 {isUser ? 'text-right' : 'text-left'}">
			{formatTime(message.timestamp)}
		</div>
	</div>
</div>
