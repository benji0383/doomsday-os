/**
 * Type definitions for the Doomsday OS Web UI.
 * These mirror the API response types from the runtime.
 */

// ============================================================
// Health Check Types
// ============================================================

export interface HealthResponse {
	status: 'healthy' | 'degraded';
	services: {
		ollama: boolean;
		kiwix: boolean;
		runtime: boolean;
	};
	timestamp: string;
	active_model: string | null;
}

// ============================================================
// Agent Types
// ============================================================

export interface AgentInfo {
	id: string;
	name: string;
	description: string;
	version: string;
	tools: string[];
}

export interface AgentListResponse {
	agents: AgentInfo[];
	count: number;
}

// ============================================================
// Model Types
// ============================================================

export interface ModelInfo {
	id: string;
	name: string;
	active: boolean;
	min_ram_gb: number;
	size_gb: number;
}

export interface ModelListResponse {
	models: ModelInfo[];
	active_model_id: string | null;
	count: number;
}

export interface ModelSelectResponse {
	status: string;
	model_id: string;
	model_name: string;
}

// ============================================================
// Chat Types
// ============================================================

export interface ChatRequest {
	agent_id: string;
	message: string;
	conversation_id?: string | null;
	model_id?: string | null;
}

/**
 * Server-Sent Event from the chat stream.
 * 
 * Event types:
 * - message: A chunk of the assistant's response
 * - tool_call: Agent is calling a tool (before execution)
 * - tool_result: Tool execution completed (after execution)
 * - done: Response is complete
 * - error: An error occurred
 */
export type ChatEvent =
	| { type: 'message'; content: string }
	| { type: 'tool_call'; name: string; arguments: Record<string, unknown> }
	| { type: 'tool_result'; name: string; success: boolean; result: string; error: string | null }
	| { type: 'done'; conversation_id: string; message_count: number }
	| { type: 'error'; message: string; details?: string };

export interface Citation {
	book: string;
	path: string;
	title: string;
	section: string | null;
}

export interface Message {
	id: string;
	role: 'user' | 'assistant' | 'system' | 'tool';
	content: string;
	timestamp: string;
	tool_calls?: ToolCall[];
	tool_results?: ToolResult[];
	citations?: Citation[];
}

export interface ToolCall {
	id: string;
	name: string;
	arguments: Record<string, unknown>;
}

export interface ToolResult {
	tool_call_id: string;
	result: string;
}

// ============================================================
// Conversation Types
// ============================================================

export interface ConversationInfo {
	id: string;
	agent_id: string;
	title: string;
	message_count: number;
	created_at: string;
	updated_at: string;
}

export interface ConversationListResponse {
	conversations: ConversationInfo[];
	count: number;
}

export interface ConversationDetail {
	id: string;
	agent_id: string;
	title: string;
	messages: Message[];
	created_at: string;
	updated_at: string;
}

// ============================================================
// UI State Types
// ============================================================

export interface AppState {
	health: HealthResponse | null;
	agents: AgentInfo[];
	models: ModelInfo[];
	conversations: ConversationInfo[];
	activeAgent: AgentInfo | null;
	activeConversation: ConversationDetail | null;
	isLoading: boolean;
	error: string | null;
}
