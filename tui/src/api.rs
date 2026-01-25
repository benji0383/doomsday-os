//! API client for the Doomsday Agent Runtime.
//!
//! This module provides a type-safe Rust client for interacting with the
//! Doomsday Agent Runtime REST API.

use anyhow::{Context, Result};
use futures::StreamExt;
use reqwest::{Client, StatusCode};
use serde::{Deserialize, Serialize};
use std::time::Duration;
use tokio::sync::mpsc;

// ============================================================
// API Types
// ============================================================

/// Health check response from the API.
#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct HealthResponse {
    pub status: String,
    pub services: Services,
    pub timestamp: String,
    #[serde(default)]
    pub active_model: Option<String>,
}

/// Service health statuses.
#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct Services {
    pub ollama: bool,
    pub kiwix: bool,
    pub runtime: bool,
}

/// Agent information.
#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct AgentInfo {
    pub id: String,
    pub name: String,
    pub description: String,
    pub version: String,
    pub tools: Vec<String>,
}

/// Response for listing agents.
#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct AgentListResponse {
    pub agents: Vec<AgentInfo>,
    pub count: usize,
}

/// Model information.
#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct ModelInfo {
    pub id: String,
    pub name: String,
    pub active: bool,
    #[serde(default)]
    pub min_ram_gb: i32,
    #[serde(default)]
    pub size_gb: f64,
}

/// Response for listing models.
#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct ModelListResponse {
    pub models: Vec<ModelInfo>,
    pub active_model_id: Option<String>,
    pub count: usize,
}

/// Response for selecting a model.
#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct ModelSelectResponse {
    pub status: String,
    pub model_id: String,
    pub model_name: String,
}

/// Chat request body.
#[derive(Debug, Clone, Serialize)]
pub struct ChatRequest {
    pub agent_id: String,
    pub message: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub conversation_id: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub model_id: Option<String>,
}

/// Conversation information.
#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct ConversationInfo {
    pub id: String,
    pub agent_id: String,
    pub title: String,
    pub message_count: usize,
    pub created_at: String,
    pub updated_at: String,
}

/// Response for listing conversations.
#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct ConversationListResponse {
    pub conversations: Vec<ConversationInfo>,
    pub count: usize,
}

/// Message in a conversation.
#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct Message {
    pub role: String,
    pub content: String,
    #[serde(default)]
    pub tool_name: Option<String>,
    #[serde(default)]
    pub tool_result: Option<String>,
}

/// Full conversation with messages.
#[derive(Debug, Clone, Deserialize, Serialize)]
pub struct ConversationDetail {
    pub id: String,
    pub agent_id: String,
    pub title: String,
    pub messages: Vec<Message>,
    pub created_at: String,
    pub updated_at: String,
}

/// Server-Sent Event from chat stream.
#[derive(Debug, Clone)]
pub enum ChatEvent {
    /// Text chunk from the agent.
    Message { content: String },
    /// Agent is calling a tool.
    ToolCall { tool: String, params: String },
    /// Tool execution result.
    ToolResult { tool: String, result: String },
    /// Response complete.
    Done {
        conversation_id: String,
        message_count: usize,
    },
    /// An error occurred.
    Error { error: String },
}

// ============================================================
// API Client
// ============================================================

/// Client for the Doomsday Agent Runtime API.
#[derive(Debug, Clone)]
pub struct DoomsdayClient {
    base_url: String,
    client: Client,
}

impl DoomsdayClient {
    /// Create a new API client.
    pub fn new(base_url: &str) -> Result<Self> {
        let client = Client::builder()
            .timeout(Duration::from_secs(30))
            .build()
            .context("Failed to create HTTP client")?;

        Ok(Self {
            base_url: base_url.trim_end_matches('/').to_string(),
            client,
        })
    }

    /// Check the health of all services.
    pub async fn health(&self) -> Result<HealthResponse> {
        let url = format!("{}/api/health", self.base_url);
        let response = self
            .client
            .get(&url)
            .send()
            .await
            .context("Failed to connect to API")?;

        if !response.status().is_success() {
            anyhow::bail!("Health check failed with status: {}", response.status());
        }

        response
            .json()
            .await
            .context("Failed to parse health response")
    }

    /// List all available agents.
    pub async fn list_agents(&self) -> Result<AgentListResponse> {
        let url = format!("{}/api/agents", self.base_url);
        let response = self
            .client
            .get(&url)
            .send()
            .await
            .context("Failed to list agents")?;

        if !response.status().is_success() {
            anyhow::bail!("List agents failed with status: {}", response.status());
        }

        response
            .json()
            .await
            .context("Failed to parse agents response")
    }

    /// Get information about a specific agent.
    pub async fn get_agent(&self, agent_id: &str) -> Result<AgentInfo> {
        let url = format!("{}/api/agents/{}", self.base_url, agent_id);
        let response = self
            .client
            .get(&url)
            .send()
            .await
            .context("Failed to get agent")?;

        match response.status() {
            StatusCode::NOT_FOUND => anyhow::bail!("Agent not found: {}", agent_id),
            status if !status.is_success() => {
                anyhow::bail!("Get agent failed with status: {}", status)
            }
            _ => {}
        }

        response
            .json()
            .await
            .context("Failed to parse agent response")
    }

    /// List all available models.
    pub async fn list_models(&self) -> Result<ModelListResponse> {
        let url = format!("{}/api/models", self.base_url);
        let response = self
            .client
            .get(&url)
            .send()
            .await
            .context("Failed to list models")?;

        if !response.status().is_success() {
            anyhow::bail!("List models failed with status: {}", response.status());
        }

        response
            .json()
            .await
            .context("Failed to parse models response")
    }

    /// Get information about a specific model.
    pub async fn get_model(&self, model_id: &str) -> Result<ModelInfo> {
        let url = format!("{}/api/models/{}", self.base_url, model_id);
        let response = self
            .client
            .get(&url)
            .send()
            .await
            .context("Failed to get model")?;

        match response.status() {
            StatusCode::NOT_FOUND => anyhow::bail!("Model not found: {}", model_id),
            status if !status.is_success() => {
                anyhow::bail!("Get model failed with status: {}", status)
            }
            _ => {}
        }

        response
            .json()
            .await
            .context("Failed to parse model response")
    }

    /// Select a model as the active model.
    pub async fn select_model(&self, model_id: &str) -> Result<ModelSelectResponse> {
        let url = format!("{}/api/models/{}/select", self.base_url, model_id);
        let response = self
            .client
            .post(&url)
            .send()
            .await
            .context("Failed to select model")?;

        match response.status() {
            StatusCode::NOT_FOUND => anyhow::bail!("Model not found: {}", model_id),
            status if !status.is_success() => {
                anyhow::bail!("Select model failed with status: {}", status)
            }
            _ => {}
        }

        response
            .json()
            .await
            .context("Failed to parse model select response")
    }

    /// List all conversations.
    pub async fn list_conversations(&self) -> Result<ConversationListResponse> {
        let url = format!("{}/api/conversations", self.base_url);
        let response = self
            .client
            .get(&url)
            .send()
            .await
            .context("Failed to list conversations")?;

        if !response.status().is_success() {
            anyhow::bail!(
                "List conversations failed with status: {}",
                response.status()
            );
        }

        response
            .json()
            .await
            .context("Failed to parse conversations response")
    }

    /// Get a specific conversation with messages.
    pub async fn get_conversation(&self, conversation_id: &str) -> Result<ConversationDetail> {
        let url = format!("{}/api/conversations/{}", self.base_url, conversation_id);
        let response = self
            .client
            .get(&url)
            .send()
            .await
            .context("Failed to get conversation")?;

        match response.status() {
            StatusCode::NOT_FOUND => {
                anyhow::bail!("Conversation not found: {}", conversation_id)
            }
            status if !status.is_success() => {
                anyhow::bail!("Get conversation failed with status: {}", status)
            }
            _ => {}
        }

        response
            .json()
            .await
            .context("Failed to parse conversation response")
    }

    /// Delete a conversation.
    pub async fn delete_conversation(&self, conversation_id: &str) -> Result<()> {
        let url = format!("{}/api/conversations/{}", self.base_url, conversation_id);
        let response = self
            .client
            .delete(&url)
            .send()
            .await
            .context("Failed to delete conversation")?;

        match response.status() {
            StatusCode::NOT_FOUND => {
                anyhow::bail!("Conversation not found: {}", conversation_id)
            }
            status if !status.is_success() => {
                anyhow::bail!("Delete conversation failed with status: {}", status)
            }
            _ => {}
        }

        Ok(())
    }

    /// Send a chat message and stream the response.
    ///
    /// Returns a channel receiver that yields ChatEvent messages.
    pub async fn chat_stream(
        &self,
        request: ChatRequest,
    ) -> Result<mpsc::Receiver<Result<ChatEvent>>> {
        let url = format!("{}/api/chat", self.base_url);
        let (tx, rx) = mpsc::channel(100);

        let response = self
            .client
            .post(&url)
            .json(&request)
            .send()
            .await
            .context("Failed to start chat")?;

        if !response.status().is_success() {
            let status = response.status();
            let body = response.text().await.unwrap_or_default();
            anyhow::bail!("Chat failed with status {}: {}", status, body);
        }

        // Spawn a task to read the SSE stream
        tokio::spawn(async move {
            let mut stream = response.bytes_stream();

            let mut buffer = String::new();

            while let Some(chunk) = stream.next().await {
                match chunk {
                    Ok(bytes) => {
                        buffer.push_str(&String::from_utf8_lossy(&bytes));

                        // Process complete SSE events
                        while let Some(event) = parse_sse_event(&mut buffer) {
                            if tx.send(Ok(event)).await.is_err() {
                                return;
                            }
                        }
                    }
                    Err(e) => {
                        let _ = tx.send(Err(anyhow::anyhow!("Stream error: {}", e))).await;
                        return;
                    }
                }
            }
        });

        Ok(rx)
    }

    /// Send a chat message and wait for the complete response.
    ///
    /// This is a convenience method that collects all streaming chunks.
    pub async fn chat(&self, request: ChatRequest) -> Result<String> {
        let mut rx = self.chat_stream(request).await?;
        let mut full_response = String::new();

        while let Some(event) = rx.recv().await {
            match event? {
                ChatEvent::Message { content } => {
                    full_response.push_str(&content);
                }
                ChatEvent::Done { .. } => break,
                ChatEvent::Error { error } => {
                    anyhow::bail!("Chat error: {}", error);
                }
                _ => {}
            }
        }

        Ok(full_response)
    }
}

/// Parse an SSE event from the buffer.
/// 
/// Handles SSE events in the format:
/// 
/// ```ignore
/// data: {"type": "message", "content": "Hello"}
/// ```
/// 
/// The event type is determined from the "type" field inside the JSON data.
fn parse_sse_event(buffer: &mut String) -> Option<ChatEvent> {
    // Look for a complete event (ends with double newline)
    let event_end = buffer.find("\n\n")?;
    let event_str = buffer[..event_end].to_string();
    buffer.drain(..=event_end + 1);

    // Parse the data field from the SSE event
    let mut data = None;

    for line in event_str.lines() {
        if let Some(value) = line.strip_prefix("data: ") {
            data = Some(value.to_string());
        }
    }

    let data = data?;

    // Parse the JSON data and determine event type from "type" field
    let json: serde_json::Value = serde_json::from_str(&data).ok()?;
    let event_type = json.get("type").and_then(|v| v.as_str())?;

    match event_type {
        "message" => {
            if let Some(content) = json.get("content").and_then(|v| v.as_str()) {
                return Some(ChatEvent::Message {
                    content: content.to_string(),
                });
            }
        }
        "tool_call" => {
            // New format: name and arguments
            let tool = json
                .get("name")
                .and_then(|v| v.as_str())
                .unwrap_or("")
                .to_string();
            let params = json.get("arguments").map(|v| v.to_string()).unwrap_or_default();
            return Some(ChatEvent::ToolCall { tool, params });
        }
        "tool_result" => {
            let tool = json
                .get("name")
                .and_then(|v| v.as_str())
                .unwrap_or("")
                .to_string();
            let result = json
                .get("result")
                .and_then(|v| v.as_str())
                .unwrap_or("")
                .to_string();
            return Some(ChatEvent::ToolResult { tool, result });
        }
        "done" => {
            let conversation_id = json
                .get("conversation_id")
                .and_then(|v| v.as_str())
                .unwrap_or("")
                .to_string();
            let message_count = json
                .get("message_count")
                .and_then(|v| v.as_u64())
                .unwrap_or(0) as usize;
            return Some(ChatEvent::Done {
                conversation_id,
                message_count,
            });
        }
        "error" => {
            let error = json
                .get("message")
                .and_then(|v| v.as_str())
                .unwrap_or("Unknown error")
                .to_string();
            return Some(ChatEvent::Error { error });
        }
        _ => {}
    }

    None
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_parse_sse_message() {
        let mut buffer =
            "data: {\"type\":\"message\",\"content\":\"Hello\"}\n\n".to_string();
        let event = parse_sse_event(&mut buffer);
        assert!(matches!(event, Some(ChatEvent::Message { content }) if content == "Hello"));
    }

    #[test]
    fn test_parse_sse_done() {
        let mut buffer =
            "data: {\"type\":\"done\",\"conversation_id\":\"123\",\"message_count\":2}\n\n"
                .to_string();
        let event = parse_sse_event(&mut buffer);
        assert!(
            matches!(event, Some(ChatEvent::Done { conversation_id, message_count }) if conversation_id == "123" && message_count == 2)
        );
    }

    #[test]
    fn test_parse_sse_error() {
        let mut buffer =
            "data: {\"type\":\"error\",\"message\":\"Something went wrong\"}\n\n"
                .to_string();
        let event = parse_sse_event(&mut buffer);
        assert!(
            matches!(event, Some(ChatEvent::Error { error }) if error == "Something went wrong")
        );
    }
    
    #[test]
    fn test_parse_sse_tool_call() {
        let mut buffer =
            "data: {\"type\":\"tool_call\",\"name\":\"calculator\",\"arguments\":{\"expr\":\"2+2\"}}\n\n"
                .to_string();
        let event = parse_sse_event(&mut buffer);
        assert!(matches!(event, Some(ChatEvent::ToolCall { tool, .. }) if tool == "calculator"));
    }
    
    #[test]
    fn test_parse_sse_tool_result() {
        let mut buffer =
            "data: {\"type\":\"tool_result\",\"name\":\"calculator\",\"success\":true,\"result\":\"4\"}\n\n"
                .to_string();
        let event = parse_sse_event(&mut buffer);
        assert!(matches!(event, Some(ChatEvent::ToolResult { tool, result }) if tool == "calculator" && result == "4"));
    }

    #[test]
    fn test_chat_request_serialization() {
        let request = ChatRequest {
            agent_id: "medical".to_string(),
            message: "Hello".to_string(),
            conversation_id: None,
            model_id: None,
        };

        let json = serde_json::to_string(&request).unwrap();
        assert!(json.contains("\"agent_id\":\"medical\""));
        assert!(json.contains("\"message\":\"Hello\""));
        // Optional fields should not be serialized when None
        assert!(!json.contains("conversation_id"));
        assert!(!json.contains("model_id"));
    }
}
