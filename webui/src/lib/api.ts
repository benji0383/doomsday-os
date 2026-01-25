/**
 * API Client for the Doomsday OS Runtime.
 * Handles all communication with the backend API.
 */

import type {
	HealthResponse,
	AgentInfo,
	AgentListResponse,
	ModelInfo,
	ModelListResponse,
	ModelSelectResponse,
	ChatRequest,
	ChatEvent,
	ConversationInfo,
	ConversationListResponse,
	ConversationDetail
} from './types';

const DEFAULT_API_URL = 'http://localhost:8000';

/**
 * Configuration for the API client.
 */
export interface ApiClientConfig {
	baseUrl?: string;
}

/**
 * API client for interacting with the Doomsday OS runtime.
 */
export class ApiClient {
	private baseUrl: string;

	constructor(config: ApiClientConfig = {}) {
		this.baseUrl = config.baseUrl || DEFAULT_API_URL;
	}

	/**
	 * Make a fetch request with error handling.
	 */
	private async fetch<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
		const url = `${this.baseUrl}${endpoint}`;
		const response = await fetch(url, {
			...options,
			headers: {
				'Content-Type': 'application/json',
				...options.headers
			}
		});

		if (!response.ok) {
			const error = await response.json().catch(() => ({ detail: response.statusText }));
			throw new Error(error.detail || `HTTP ${response.status}: ${response.statusText}`);
		}

		return response.json();
	}

	// ============================================================
	// Health Check
	// ============================================================

	/**
	 * Check the health of all services.
	 */
	async health(): Promise<HealthResponse> {
		return this.fetch<HealthResponse>('/api/health');
	}

	// ============================================================
	// Agents
	// ============================================================

	/**
	 * List all available agents.
	 */
	async listAgents(): Promise<AgentListResponse> {
		return this.fetch<AgentListResponse>('/api/agents');
	}

	/**
	 * Get details for a specific agent.
	 */
	async getAgent(agentId: string): Promise<AgentInfo> {
		return this.fetch<AgentInfo>(`/api/agents/${encodeURIComponent(agentId)}`);
	}

	// ============================================================
	// Models
	// ============================================================

	/**
	 * List all available models.
	 */
	async listModels(): Promise<ModelListResponse> {
		return this.fetch<ModelListResponse>('/api/models');
	}

	/**
	 * Get details for a specific model.
	 */
	async getModel(modelId: string): Promise<ModelInfo> {
		return this.fetch<ModelInfo>(`/api/models/${encodeURIComponent(modelId)}`);
	}

	/**
	 * Select a model to use.
	 */
	async selectModel(modelId: string): Promise<ModelSelectResponse> {
		return this.fetch<ModelSelectResponse>(`/api/models/${encodeURIComponent(modelId)}/select`, {
			method: 'POST'
		});
	}

	// ============================================================
	// Conversations
	// ============================================================

	/**
	 * List all conversations.
	 */
	async listConversations(): Promise<ConversationListResponse> {
		return this.fetch<ConversationListResponse>('/api/conversations');
	}

	/**
	 * Get details for a specific conversation.
	 */
	async getConversation(conversationId: string): Promise<ConversationDetail> {
		return this.fetch<ConversationDetail>(
			`/api/conversations/${encodeURIComponent(conversationId)}`
		);
	}

	/**
	 * Delete a conversation.
	 */
	async deleteConversation(conversationId: string): Promise<void> {
		await this.fetch(`/api/conversations/${encodeURIComponent(conversationId)}`, {
			method: 'DELETE'
		});
	}

	// ============================================================
	// Chat
	// ============================================================

	/**
	 * Send a chat message and receive streaming response.
	 * Uses Server-Sent Events for streaming.
	 * 
	 * Yields events:
	 * - message: A chunk of the assistant's response
	 * - tool_call: Agent is calling a tool (before execution)
	 * - tool_result: Tool execution completed (after execution)
	 * - done: Response is complete
	 * - error: An error occurred
	 */
	async *chatStream(request: ChatRequest): AsyncGenerator<ChatEvent, void, unknown> {
		const url = `${this.baseUrl}/api/chat`;
		const response = await fetch(url, {
			method: 'POST',
			headers: {
				'Content-Type': 'application/json',
				Accept: 'text/event-stream'
			},
			body: JSON.stringify(request)
		});

		if (!response.ok) {
			const error = await response.json().catch(() => ({ detail: response.statusText }));
			throw new Error(error.detail || `HTTP ${response.status}: ${response.statusText}`);
		}

		const reader = response.body?.getReader();
		if (!reader) {
			throw new Error('No response body');
		}

		const decoder = new TextDecoder();
		let buffer = '';

		try {
			while (true) {
				const { done, value } = await reader.read();
				if (done) break;

				buffer += decoder.decode(value, { stream: true });

				// Parse SSE events from buffer
				const lines = buffer.split('\n');
				buffer = lines.pop() || ''; // Keep incomplete line in buffer

				for (const line of lines) {
					if (line.startsWith('data: ')) {
						const data = line.slice(6);
						if (data === '[DONE]') {
							return;
						}
						try {
							const event = JSON.parse(data) as ChatEvent;
							yield event;
						} catch {
							// Ignore invalid JSON
							console.warn('Failed to parse SSE event:', data);
						}
					}
				}
			}
		} finally {
			reader.releaseLock();
		}
	}

	/**
	 * Send a chat message and wait for complete response.
	 * Collects all streaming events into a single response.
	 */
	async chat(request: ChatRequest): Promise<{
		content: string;
		conversationId: string;
		toolCalls: Array<{ name: string; arguments: Record<string, unknown>; result?: string; success?: boolean }>;
	}> {
		let content = '';
		let conversationId = '';
		const toolCalls: Array<{
			name: string;
			arguments: Record<string, unknown>;
			result?: string;
			success?: boolean;
		}> = [];

		for await (const event of this.chatStream(request)) {
			switch (event.type) {
				case 'message':
					content += event.content || '';
					break;
				case 'tool_call':
					toolCalls.push({
						name: event.name,
						arguments: event.arguments
					});
					break;
				case 'tool_result':
					{
						const lastTool = toolCalls[toolCalls.length - 1];
						if (lastTool && lastTool.name === event.name) {
							lastTool.result = event.result;
							lastTool.success = event.success;
						}
					}
					break;
				case 'done':
					conversationId = event.conversation_id || '';
					break;
				case 'error':
					throw new Error(event.message || 'Unknown error');
			}
		}

		return { content, conversationId, toolCalls };
	}
}

// ============================================================
// Default Client Instance
// ============================================================

/**
 * Default API client instance.
 * Can be reconfigured at runtime if needed.
 */
export const api = new ApiClient();
