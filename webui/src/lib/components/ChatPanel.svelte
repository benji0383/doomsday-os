<script lang="ts">
	import ChatMessage from './ChatMessage.svelte';
	import ChatInput from './ChatInput.svelte';
	import StreamingToolCalls from './StreamingToolCalls.svelte';
	import {
		messages,
		selectedAgent,
		isChatLoading,
		sendMessage,
		error,
		clearError
	} from '$lib/stores';

	interface ActiveToolCall {
		name: string;
		arguments: Record<string, unknown>;
		result?: string;
		success?: boolean;
		status: 'calling' | 'complete';
	}

	let messagesContainer: HTMLDivElement | undefined = $state();
	let streamingContent = $state('');
	let activeToolCalls = $state<ActiveToolCall[]>([]);

	// Auto-scroll to bottom when messages change
	$effect(() => {
		if (messagesContainer && $messages) {
			messagesContainer.scrollTop = messagesContainer.scrollHeight;
		}
	});

	// Auto-scroll when streaming content updates
	$effect(() => {
		if (messagesContainer && (streamingContent || activeToolCalls.length > 0)) {
			messagesContainer.scrollTop = messagesContainer.scrollHeight;
		}
	});

	async function handleSend(event: CustomEvent<string>) {
		const message = event.detail;
		streamingContent = '';
		activeToolCalls = [];

		try {
			for await (const chunk of sendMessage(message)) {
				if (chunk.type === 'message' && chunk.content) {
					streamingContent += chunk.content;
				} else if (chunk.type === 'tool_call' && chunk.toolName) {
					// Add new tool call
					activeToolCalls = [
						...activeToolCalls,
						{
							name: chunk.toolName,
							arguments: chunk.toolArgs || {},
							status: 'calling'
						}
					];
				} else if (chunk.type === 'tool_result' && chunk.toolName) {
					// Mark tool call as complete with result and success status
					activeToolCalls = activeToolCalls.map((tc) =>
						tc.name === chunk.toolName && tc.status === 'calling'
							? { 
								...tc, 
								status: 'complete' as const, 
								result: chunk.toolResult,
								success: chunk.success 
							}
							: tc
					);
				}
			}
		} catch (e) {
			console.error('Chat error:', e);
		} finally {
			streamingContent = '';
			activeToolCalls = [];
		}
	}
</script>

<div class="flex flex-col h-full">
	<!-- Header -->
	<div class="flex items-center justify-between px-4 py-3 border-b border-gray-200 dark:border-gray-700 bg-white dark:bg-gray-900">
		<div>
			{#if $selectedAgent}
				<h2 class="text-lg font-semibold text-gray-900 dark:text-gray-100">
					{$selectedAgent.name}
				</h2>
				<p class="text-sm text-gray-500 dark:text-gray-400">
					{$selectedAgent.description}
				</p>
			{:else}
				<h2 class="text-lg font-semibold text-gray-900 dark:text-gray-100">
					Select an Agent
				</h2>
				<p class="text-sm text-gray-500 dark:text-gray-400">
					Choose an agent from the sidebar to start chatting
				</p>
			{/if}
		</div>
	</div>

	<!-- Error banner -->
	{#if $error}
		<div class="bg-red-100 dark:bg-red-900 border-b border-red-300 dark:border-red-700 px-4 py-2 flex items-center justify-between">
			<span class="text-red-800 dark:text-red-200 text-sm">{$error}</span>
			<button
				onclick={() => clearError()}
				aria-label="Dismiss error"
				class="text-red-600 dark:text-red-400 hover:text-red-800 dark:hover:text-red-200"
			>
				<svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
					<path fill-rule="evenodd" d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z" clip-rule="evenodd" />
				</svg>
			</button>
		</div>
	{/if}

	<!-- Messages -->
	<div
		bind:this={messagesContainer}
		class="flex-1 overflow-y-auto p-4 bg-gray-50 dark:bg-gray-950"
	>
		{#if $messages.length === 0 && !streamingContent}
			<div class="flex items-center justify-center h-full">
				<div class="text-center text-gray-500 dark:text-gray-400">
					{#if $selectedAgent}
						<svg xmlns="http://www.w3.org/2000/svg" class="h-16 w-16 mx-auto mb-4 opacity-50" fill="none" viewBox="0 0 24 24" stroke="currentColor">
							<path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z" />
						</svg>
						<p class="text-lg font-medium">Start a conversation</p>
						<p class="text-sm">Send a message to begin chatting with {$selectedAgent.name}</p>
					{:else}
						<svg xmlns="http://www.w3.org/2000/svg" class="h-16 w-16 mx-auto mb-4 opacity-50" fill="none" viewBox="0 0 24 24" stroke="currentColor">
							<path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M17 20h5v-2a3 3 0 00-5.356-1.857M17 20H7m10 0v-2c0-.656-.126-1.283-.356-1.857M7 20H2v-2a3 3 0 015.356-1.857M7 20v-2c0-.656.126-1.283.356-1.857m0 0a5.002 5.002 0 019.288 0M15 7a3 3 0 11-6 0 3 3 0 016 0zm6 3a2 2 0 11-4 0 2 2 0 014 0zM7 10a2 2 0 11-4 0 2 2 0 014 0z" />
						</svg>
						<p class="text-lg font-medium">No agent selected</p>
						<p class="text-sm">Select an agent from the sidebar to start chatting</p>
					{/if}
				</div>
			</div>
		{:else}
			{#each $messages as message (message.id)}
				<ChatMessage {message} />
			{/each}

			<!-- Streaming tool calls indicator -->
			{#if activeToolCalls.length > 0}
				<StreamingToolCalls toolCalls={activeToolCalls} />
			{/if}

			<!-- Streaming response -->
			{#if streamingContent}
				<div class="flex justify-start mb-4">
					<div class="max-w-[80%] rounded-lg px-4 py-3 bg-gray-100 dark:bg-gray-800 text-gray-900 dark:text-gray-100">
						<div class="text-xs font-semibold mb-1 opacity-70">Assistant</div>
						<div class="prose prose-sm dark:prose-invert max-w-none whitespace-pre-wrap">
							{streamingContent}
							<span class="inline-block w-2 h-4 bg-blue-500 animate-pulse ml-0.5"></span>
						</div>
					</div>
				</div>
			{/if}

			<!-- Loading indicator (shown when waiting for response, before tool calls or streaming) -->
			{#if $isChatLoading && !streamingContent && activeToolCalls.length === 0}
				<div class="flex justify-start mb-4">
					<div class="rounded-lg px-4 py-3 bg-gray-100 dark:bg-gray-800">
						<div class="flex items-center gap-2 text-gray-500 dark:text-gray-400">
							<svg class="animate-spin h-4 w-4" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
								<circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>
								<path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
							</svg>
							<span class="text-sm">Thinking...</span>
						</div>
					</div>
				</div>
			{/if}
		{/if}
	</div>

	<!-- Input -->
	{#if $selectedAgent}
		<ChatInput on:send={handleSend} />
	{/if}
</div>
