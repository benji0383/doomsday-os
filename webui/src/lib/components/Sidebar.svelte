<script lang="ts">
	import {
		agents,
		models,
		conversations,
		selectedAgentId,
		selectedConversationId,
		health,
		isHealthy,
		activeModel,
		selectAgent,
		selectModel,
		loadConversation,
		newConversation,
		deleteConversation,
		sidebarCollapsed,
		toggleSidebar
	} from '$lib/stores';
	import type { AgentInfo, ModelInfo, ConversationInfo } from '$lib/types';

	// Group conversations by agent
	const conversationsByAgent = $derived.by(() => {
		const grouped: Record<string, ConversationInfo[]> = {};
		for (const conv of $conversations) {
			if (!grouped[conv.agent_id]) {
				grouped[conv.agent_id] = [];
			}
			grouped[conv.agent_id].push(conv);
		}
		return grouped;
	});

	// Format date for display
	function formatDate(timestamp: string): string {
		const date = new Date(timestamp);
		const now = new Date();
		const diff = now.getTime() - date.getTime();
		const days = Math.floor(diff / (1000 * 60 * 60 * 24));

		if (days === 0) {
			return 'Today';
		} else if (days === 1) {
			return 'Yesterday';
		} else if (days < 7) {
			return `${days} days ago`;
		} else {
			return date.toLocaleDateString();
		}
	}

	function handleSelectAgent(agent: AgentInfo) {
		selectAgent(agent.id);
		newConversation();
	}

	function handleSelectConversation(conv: ConversationInfo) {
		loadConversation(conv.id);
	}

	function handleDeleteConversation(e: Event, convId: string) {
		e.stopPropagation();
		if (confirm('Delete this conversation?')) {
			deleteConversation(convId);
		}
	}

	function handleSelectModel(model: ModelInfo) {
		if (!model.active) {
			selectModel(model.id);
		}
	}
</script>

<aside
	class="flex flex-col h-full bg-gray-100 dark:bg-gray-900 border-r border-gray-200 dark:border-gray-700 transition-all duration-300 {$sidebarCollapsed ? 'w-16' : 'w-72'}"
>
	<!-- Header -->
	<div class="flex items-center justify-between p-4 border-b border-gray-200 dark:border-gray-700">
		{#if !$sidebarCollapsed}
			<h1 class="text-xl font-bold text-gray-900 dark:text-gray-100">Doomsday OS</h1>
		{/if}
		<button
			onclick={() => toggleSidebar()}
			class="p-2 rounded-lg hover:bg-gray-200 dark:hover:bg-gray-800 text-gray-600 dark:text-gray-400"
		>
			{#if $sidebarCollapsed}
				<svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
					<path fill-rule="evenodd" d="M7.293 14.707a1 1 0 010-1.414L10.586 10 7.293 6.707a1 1 0 011.414-1.414l4 4a1 1 0 010 1.414l-4 4a1 1 0 01-1.414 0z" clip-rule="evenodd" />
				</svg>
			{:else}
				<svg xmlns="http://www.w3.org/2000/svg" class="h-5 w-5" viewBox="0 0 20 20" fill="currentColor">
					<path fill-rule="evenodd" d="M12.707 5.293a1 1 0 010 1.414L9.414 10l3.293 3.293a1 1 0 01-1.414 1.414l-4-4a1 1 0 010-1.414l4-4a1 1 0 011.414 0z" clip-rule="evenodd" />
				</svg>
			{/if}
		</button>
	</div>

	{#if !$sidebarCollapsed}
		<div class="flex-1 overflow-y-auto">
			<!-- Health Status -->
			<div class="p-4 border-b border-gray-200 dark:border-gray-700">
				<div class="flex items-center gap-2 mb-2">
					<div class="w-2 h-2 rounded-full {$isHealthy ? 'bg-green-500' : 'bg-red-500'}"></div>
					<span class="text-sm font-medium text-gray-700 dark:text-gray-300">
						{$isHealthy ? 'Services Online' : 'Services Degraded'}
					</span>
				</div>
				{#if $health}
					<div class="text-xs text-gray-500 dark:text-gray-400 space-y-0.5">
						<div class="flex items-center gap-1">
							<span class="w-2 h-2 rounded-full {$health.services.ollama ? 'bg-green-500' : 'bg-red-500'}"></span>
							<span>Ollama</span>
						</div>
						<div class="flex items-center gap-1">
							<span class="w-2 h-2 rounded-full {$health.services.kiwix ? 'bg-green-500' : 'bg-red-500'}"></span>
							<span>Kiwix</span>
						</div>
					</div>
				{/if}
			</div>

			<!-- Model Selection -->
			{#if $models.length > 0}
				<div class="p-4 border-b border-gray-200 dark:border-gray-700">
					<h3 class="text-xs font-semibold uppercase tracking-wider text-gray-500 dark:text-gray-400 mb-2">
						Model
					</h3>
					<select
						onchange={(e) => {
							const model = $models.find(m => m.id === (e.target as HTMLSelectElement).value);
							if (model) handleSelectModel(model);
						}}
						class="w-full rounded-lg border border-gray-300 dark:border-gray-600 bg-white dark:bg-gray-800 px-3 py-2 text-sm text-gray-900 dark:text-gray-100 focus:border-blue-500 focus:outline-none"
					>
						{#each $models as model}
							<option value={model.id} selected={model.active}>
								{model.name} {model.active ? '✓' : ''}
							</option>
						{/each}
					</select>
				</div>
			{/if}

			<!-- Agents -->
			<div class="p-4 border-b border-gray-200 dark:border-gray-700">
				<div class="flex items-center justify-between mb-2">
					<h3 class="text-xs font-semibold uppercase tracking-wider text-gray-500 dark:text-gray-400">
						Agents
					</h3>
					<button
						onclick={() => newConversation()}
						class="text-blue-600 dark:text-blue-400 hover:text-blue-800 dark:hover:text-blue-300 text-xs font-medium"
					>
						+ New Chat
					</button>
				</div>
				<ul class="space-y-1">
					{#each $agents as agent}
						<li>
							<button
								onclick={() => handleSelectAgent(agent)}
								class="w-full text-left px-3 py-2 rounded-lg text-sm transition-colors {$selectedAgentId === agent.id && !$selectedConversationId
									? 'bg-blue-100 dark:bg-blue-900 text-blue-900 dark:text-blue-100'
									: 'text-gray-700 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-800'}"
							>
								<div class="font-medium">{agent.name}</div>
								<div class="text-xs text-gray-500 dark:text-gray-400 truncate">
									{agent.description}
								</div>
							</button>
						</li>
					{/each}
				</ul>
			</div>

			<!-- Conversations -->
			{#if $conversations.length > 0}
				<div class="p-4">
					<h3 class="text-xs font-semibold uppercase tracking-wider text-gray-500 dark:text-gray-400 mb-2">
						Recent Conversations
					</h3>
					<ul class="space-y-1">
						{#each $conversations.slice(0, 10) as conv}
							<li>
								<div
									role="button"
									tabindex="0"
									onclick={() => handleSelectConversation(conv)}
									onkeydown={(e) => e.key === 'Enter' && handleSelectConversation(conv)}
									class="w-full text-left px-3 py-2 rounded-lg text-sm transition-colors group cursor-pointer {$selectedConversationId === conv.id
										? 'bg-blue-100 dark:bg-blue-900 text-blue-900 dark:text-blue-100'
										: 'text-gray-700 dark:text-gray-300 hover:bg-gray-200 dark:hover:bg-gray-800'}"
								>
									<div class="flex items-center justify-between">
										<span class="font-medium truncate flex-1">{conv.title}</span>
										<button
											onclick={(e) => handleDeleteConversation(e, conv.id)}
											aria-label="Delete conversation"
											class="opacity-0 group-hover:opacity-100 p-1 text-gray-500 hover:text-red-600 dark:text-gray-400 dark:hover:text-red-400 transition-opacity"
										>
											<svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" viewBox="0 0 20 20" fill="currentColor">
												<path fill-rule="evenodd" d="M9 2a1 1 0 00-.894.553L7.382 4H4a1 1 0 000 2v10a2 2 0 002 2h8a2 2 0 002-2V6a1 1 0 100-2h-3.382l-.724-1.447A1 1 0 0011 2H9zM7 8a1 1 0 012 0v6a1 1 0 11-2 0V8zm5-1a1 1 0 00-1 1v6a1 1 0 102 0V8a1 1 0 00-1-1z" clip-rule="evenodd" />
											</svg>
										</button>
									</div>
									<div class="flex items-center justify-between text-xs text-gray-500 dark:text-gray-400 mt-0.5">
										<span>{$agents.find(a => a.id === conv.agent_id)?.name || conv.agent_id}</span>
										<span>{formatDate(conv.updated_at)}</span>
									</div>
								</div>
							</li>
						{/each}
					</ul>
				</div>
			{/if}
		</div>
	{:else}
		<!-- Collapsed sidebar icons -->
		<div class="flex-1 py-4">
			<!-- Health indicator -->
			<div class="flex justify-center mb-4">
				<div class="w-3 h-3 rounded-full {$isHealthy ? 'bg-green-500' : 'bg-red-500'}"></div>
			</div>

			<!-- Agent icons -->
			{#each $agents as agent}
				<button
					onclick={() => handleSelectAgent(agent)}
					class="w-full p-3 flex justify-center hover:bg-gray-200 dark:hover:bg-gray-800 {$selectedAgentId === agent.id ? 'bg-blue-100 dark:bg-blue-900' : ''}"
					title={agent.name}
				>
					<svg xmlns="http://www.w3.org/2000/svg" class="h-6 w-6 text-gray-600 dark:text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
						<path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
					</svg>
				</button>
			{/each}
		</div>
	{/if}
</aside>
