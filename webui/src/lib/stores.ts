/**
 * Svelte stores for application state management.
 */

import { writable, derived, get } from 'svelte/store';
import type {
	HealthResponse,
	AgentInfo,
	ModelInfo,
	ConversationInfo,
	ConversationDetail,
	Message
} from './types';
import { api } from './api';

// ============================================================
// Core Stores
// ============================================================

/** Health status of the runtime services */
export const health = writable<HealthResponse | null>(null);

/** List of available agents */
export const agents = writable<AgentInfo[]>([]);

/** List of available models */
export const models = writable<ModelInfo[]>([]);

/** List of conversations */
export const conversations = writable<ConversationInfo[]>([]);

/** Currently selected agent */
export const selectedAgentId = writable<string | null>(null);

/** Currently selected conversation */
export const selectedConversationId = writable<string | null>(null);

/** Current conversation details (including messages) */
export const currentConversation = writable<ConversationDetail | null>(null);

/** Whether the app is loading initial data */
export const isInitializing = writable(true);

/** Whether a chat request is in progress */
export const isChatLoading = writable(false);

/** Global error message */
export const error = writable<string | null>(null);

/** Sidebar collapsed state */
export const sidebarCollapsed = writable(false);

// ============================================================
// Derived Stores
// ============================================================

/** Currently selected agent object */
export const selectedAgent = derived(
	[agents, selectedAgentId],
	([$agents, $selectedAgentId]) => $agents.find((a) => a.id === $selectedAgentId) || null
);

/** Currently active model */
export const activeModel = derived([models], ([$models]) => $models.find((m) => m.active) || null);

/** Whether services are healthy */
export const isHealthy = derived(
	[health],
	([$health]) => $health?.status === 'healthy' || false
);

/** Messages in current conversation */
export const messages = derived(
	[currentConversation],
	([$currentConversation]) => $currentConversation?.messages || []
);

// ============================================================
// Actions
// ============================================================

/**
 * Initialize the application state.
 * Fetches health, agents, models, and conversations.
 */
export async function initialize(): Promise<void> {
	isInitializing.set(true);
	error.set(null);

	try {
		// Fetch all initial data in parallel
		const [healthData, agentsData, modelsData, conversationsData] = await Promise.all([
			api.health().catch((e) => {
				console.error('Failed to fetch health:', e);
				return null;
			}),
			api.listAgents().catch((e) => {
				console.error('Failed to fetch agents:', e);
				return { agents: [], count: 0 };
			}),
			api.listModels().catch((e) => {
				console.error('Failed to fetch models:', e);
				return { models: [], active_model_id: null, count: 0 };
			}),
			api.listConversations().catch((e) => {
				console.error('Failed to fetch conversations:', e);
				return { conversations: [], count: 0 };
			})
		]);

		health.set(healthData);
		agents.set(agentsData.agents);
		models.set(modelsData.models);
		conversations.set(conversationsData.conversations);

		// Select first agent by default if none selected
		if (agentsData.agents.length > 0 && get(selectedAgentId) === null) {
			selectedAgentId.set(agentsData.agents[0].id);
		}
	} catch (e) {
		error.set(e instanceof Error ? e.message : 'Failed to initialize');
	} finally {
		isInitializing.set(false);
	}
}

/**
 * Refresh health status.
 */
export async function refreshHealth(): Promise<void> {
	try {
		const healthData = await api.health();
		health.set(healthData);
	} catch (e) {
		console.error('Failed to refresh health:', e);
	}
}

/**
 * Select an agent to chat with.
 */
export function selectAgent(agentId: string): void {
	selectedAgentId.set(agentId);
	// Clear current conversation when switching agents
	selectedConversationId.set(null);
	currentConversation.set(null);
}

/**
 * Select a model to use.
 */
export async function selectModel(modelId: string): Promise<void> {
	try {
		await api.selectModel(modelId);
		// Refresh models to update active state
		const modelsData = await api.listModels();
		models.set(modelsData.models);
	} catch (e) {
		error.set(e instanceof Error ? e.message : 'Failed to select model');
	}
}

/**
 * Load a conversation by ID.
 */
export async function loadConversation(conversationId: string): Promise<void> {
	try {
		const conversation = await api.getConversation(conversationId);
		// Ensure all messages have IDs (fallback for older data)
		const messagesWithIds = conversation.messages.map((msg, idx) => ({
			...msg,
			id: msg.id || `fallback-${conversationId}-${idx}`
		}));
		selectedConversationId.set(conversationId);
		currentConversation.set({
			...conversation,
			messages: messagesWithIds
		});
		// Also select the agent for this conversation
		selectedAgentId.set(conversation.agent_id);
	} catch (e) {
		error.set(e instanceof Error ? e.message : 'Failed to load conversation');
	}
}

/**
 * Start a new conversation.
 */
export function newConversation(): void {
	selectedConversationId.set(null);
	currentConversation.set(null);
}

/**
 * Delete a conversation.
 */
export async function deleteConversation(conversationId: string): Promise<void> {
	try {
		await api.deleteConversation(conversationId);
		// Refresh conversations list
		const conversationsData = await api.listConversations();
		conversations.set(conversationsData.conversations);
		// Clear current conversation if it was deleted
		if (get(selectedConversationId) === conversationId) {
			selectedConversationId.set(null);
			currentConversation.set(null);
		}
	} catch (e) {
		error.set(e instanceof Error ? e.message : 'Failed to delete conversation');
	}
}

/**
 * Send a chat message.
 * Returns an async generator that yields events as they arrive.
 */
export async function* sendMessage(
	message: string
): AsyncGenerator<{ type: string; content?: string; toolName?: string; toolArgs?: Record<string, unknown>; toolResult?: string; success?: boolean }, void, unknown> {
	const agentId = get(selectedAgentId);
	if (!agentId) {
		throw new Error('No agent selected');
	}

	isChatLoading.set(true);
	error.set(null);

	try {
		const request = {
			agent_id: agentId,
			message: message,
			conversation_id: get(selectedConversationId)
		};

		// Add user message to current conversation immediately
		const userMessage: Message = {
			id: crypto.randomUUID(),
			role: 'user',
			content: message,
			timestamp: new Date().toISOString()
		};

		currentConversation.update((conv) => {
			if (conv) {
				return {
					...conv,
					messages: [...conv.messages, userMessage]
				};
			}
			return {
				id: '',
				agent_id: agentId,
				title: message.slice(0, 50),
				messages: [userMessage],
				created_at: new Date().toISOString(),
				updated_at: new Date().toISOString()
			};
		});

		// Stream the response
		let assistantContent = '';
		let conversationId = '';

		for await (const event of api.chatStream(request)) {
			switch (event.type) {
				case 'message':
					assistantContent += event.content || '';
					yield { type: 'message', content: event.content };
					break;
				case 'tool_call':
					yield {
						type: 'tool_call',
						toolName: event.name,
						toolArgs: event.arguments
					};
					break;
				case 'tool_result':
					yield {
						type: 'tool_result',
						toolName: event.name,
						toolResult: event.result,
						success: event.success
					};
					break;
				case 'done':
					conversationId = event.conversation_id || '';
					break;
				case 'error':
					throw new Error(event.message || 'Unknown error');
			}
		}

		// Update conversation with assistant message
		const assistantMessage: Message = {
			id: crypto.randomUUID(),
			role: 'assistant',
			content: assistantContent,
			timestamp: new Date().toISOString()
		};

		currentConversation.update((conv) => {
			if (conv) {
				return {
					...conv,
					id: conversationId || conv.id,
					messages: [...conv.messages, assistantMessage]
				};
			}
			return null;
		});

		// Update conversation ID
		if (conversationId) {
			selectedConversationId.set(conversationId);
		}

		// Refresh conversations list
		const conversationsData = await api.listConversations();
		conversations.set(conversationsData.conversations);
	} catch (e) {
		error.set(e instanceof Error ? e.message : 'Failed to send message');
		throw e;
	} finally {
		isChatLoading.set(false);
	}
}

/**
 * Clear the current error.
 */
export function clearError(): void {
	error.set(null);
}

/**
 * Toggle sidebar collapsed state.
 */
export function toggleSidebar(): void {
	sidebarCollapsed.update((v) => !v);
}
