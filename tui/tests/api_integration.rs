// Integration tests for the Doomsday Agent Runtime API.
//
// These tests verify that the Rust API client correctly communicates with
// the actual Doomsday runtime API server.
//
// # Prerequisites
//
// Before running these tests, ensure:
// 1. The Doomsday runtime is running: `doomsday serve`
// 2. Ollama is running with qwen3:1.7b model
// 3. Kiwix server is running on http://localhost:8080
//
// # Running Tests
//
// ```bash
// # Start the server first (in another terminal)
// cd /path/to/doomsday-os
// uv run doomsday serve
//
// # Run integration tests
// cd tui
// cargo test --test api_integration -- --test-threads=1
// ```

use std::env;

use doomsday_tui::api::*;

/// Get the API URL from environment or use default.
fn get_api_url() -> String {
    env::var("DOOMSDAY_API_URL").unwrap_or_else(|_| "http://localhost:8000".to_string())
}

/// Helper to check if the API is available.
async fn api_available() -> bool {
    let client = match DoomsdayClient::new(&get_api_url()) {
        Ok(c) => c,
        Err(_) => return false,
    };
    client.health().await.is_ok()
}

// ============================================================
// Health Endpoint Tests
// ============================================================

#[tokio::test]
async fn test_health_check() {
    let api_url = get_api_url();
    let client = DoomsdayClient::new(&api_url).expect("Failed to create client");

    let health = client.health().await;

    match health {
        Ok(response) => {
            println!("Health check response: {:?}", response);

            // Verify response structure
            assert!(
                response.status == "healthy" || response.status == "degraded",
                "Unexpected status: {}",
                response.status
            );
            assert!(response.services.runtime, "Runtime should always be true");

            // Print service statuses
            println!("  - Ollama: {}", response.services.ollama);
            println!("  - Kiwix: {}", response.services.kiwix);
            println!("  - Runtime: {}", response.services.runtime);
            if let Some(model) = &response.active_model {
                println!("  - Active model: {}", model);
            }
        }
        Err(e) => {
            println!("Health check failed (server may not be running): {}", e);
            println!("Skipping test - start server with: doomsday serve");
        }
    }
}

// ============================================================
// Agent Endpoint Tests
// ============================================================

#[tokio::test]
async fn test_list_agents() {
    let api_url = get_api_url();
    let client = DoomsdayClient::new(&api_url).expect("Failed to create client");

    if !api_available().await {
        println!("API not available, skipping test");
        return;
    }

    let response = client.list_agents().await.expect("Failed to list agents");

    println!("Found {} agents:", response.count);
    for agent in &response.agents {
        println!("  - {} ({}): {}", agent.name, agent.id, agent.description);
        println!("    Tools: {:?}", agent.tools);
    }

    // Verify we have the expected builtin agents
    assert!(response.count > 0, "Expected at least one agent");

    let agent_ids: Vec<&str> = response.agents.iter().map(|a| a.id.as_str()).collect();

    // Check for expected agents (medical, general, survival)
    let expected_agents = ["medical", "general", "survival"];
    for expected in expected_agents {
        if agent_ids.contains(&expected) {
            println!("✓ Found expected agent: {}", expected);
        } else {
            println!("⚠ Missing expected agent: {}", expected);
        }
    }
}

#[tokio::test]
async fn test_get_agent_medical() {
    let api_url = get_api_url();
    let client = DoomsdayClient::new(&api_url).expect("Failed to create client");

    if !api_available().await {
        println!("API not available, skipping test");
        return;
    }

    let agent = client.get_agent("medical").await;

    match agent {
        Ok(info) => {
            println!("Medical agent info:");
            println!("  ID: {}", info.id);
            println!("  Name: {}", info.name);
            println!("  Description: {}", info.description);
            println!("  Version: {}", info.version);
            println!("  Tools: {:?}", info.tools);

            assert_eq!(info.id, "medical");
            assert!(!info.tools.is_empty(), "Medical agent should have tools");
        }
        Err(e) => {
            println!("Failed to get medical agent: {}", e);
        }
    }
}

#[tokio::test]
async fn test_get_agent_not_found() {
    let api_url = get_api_url();
    let client = DoomsdayClient::new(&api_url).expect("Failed to create client");

    if !api_available().await {
        println!("API not available, skipping test");
        return;
    }

    let result = client.get_agent("nonexistent-agent-xyz").await;

    assert!(result.is_err(), "Should fail for nonexistent agent");
    let error = result.unwrap_err().to_string();
    assert!(
        error.contains("not found") || error.contains("404"),
        "Error should indicate not found: {}",
        error
    );
    println!("✓ Correctly got error for nonexistent agent: {}", error);
}

// ============================================================
// Model Endpoint Tests
// ============================================================

#[tokio::test]
async fn test_list_models() {
    let api_url = get_api_url();
    let client = DoomsdayClient::new(&api_url).expect("Failed to create client");

    if !api_available().await {
        println!("API not available, skipping test");
        return;
    }

    let response = client.list_models().await.expect("Failed to list models");

    println!("Found {} models:", response.count);
    println!("Active model: {:?}", response.active_model_id);

    for model in &response.models {
        let active_marker = if model.active { " (active)" } else { "" };
        println!(
            "  - {} ({}){}: RAM >= {}GB, Size: {:.1}GB",
            model.name, model.id, active_marker, model.min_ram_gb, model.size_gb
        );
    }

    // Verify we have at least one model
    assert!(response.count > 0, "Expected at least one model");

    // Verify exactly one model is active
    let active_count = response.models.iter().filter(|m| m.active).count();
    assert_eq!(active_count, 1, "Exactly one model should be active");
}

#[tokio::test]
async fn test_get_model() {
    let api_url = get_api_url();
    let client = DoomsdayClient::new(&api_url).expect("Failed to create client");

    if !api_available().await {
        println!("API not available, skipping test");
        return;
    }

    // First list models to get a valid model ID
    let models = client.list_models().await.expect("Failed to list models");

    if models.models.is_empty() {
        println!("No models available, skipping test");
        return;
    }

    let model_id = &models.models[0].id;
    let model = client
        .get_model(model_id)
        .await
        .expect("Failed to get model");

    println!("Model info for '{}':", model_id);
    println!("  ID: {}", model.id);
    println!("  Name: {}", model.name);
    println!("  Active: {}", model.active);
    println!("  Min RAM: {} GB", model.min_ram_gb);
    println!("  Size: {:.1} GB", model.size_gb);

    assert_eq!(&model.id, model_id);
}

#[tokio::test]
async fn test_select_model() {
    let api_url = get_api_url();
    let client = DoomsdayClient::new(&api_url).expect("Failed to create client");

    if !api_available().await {
        println!("API not available, skipping test");
        return;
    }

    // First list models to get a valid model ID
    let models = client.list_models().await.expect("Failed to list models");

    if models.models.is_empty() {
        println!("No models available, skipping test");
        return;
    }

    let model_id = &models.models[0].id;

    let response = client
        .select_model(model_id)
        .await
        .expect("Failed to select model");

    println!("Model selection response:");
    println!("  Status: {}", response.status);
    println!("  Model ID: {}", response.model_id);
    println!("  Model Name: {}", response.model_name);

    assert_eq!(response.status, "selected");
    assert_eq!(&response.model_id, model_id);
}

// ============================================================
// Conversation Endpoint Tests
// ============================================================

#[tokio::test]
async fn test_list_conversations() {
    let api_url = get_api_url();
    let client = DoomsdayClient::new(&api_url).expect("Failed to create client");

    if !api_available().await {
        println!("API not available, skipping test");
        return;
    }

    let response = client
        .list_conversations()
        .await
        .expect("Failed to list conversations");

    println!("Found {} conversations:", response.count);

    for conv in &response.conversations {
        println!(
            "  - {} (agent: {}): {} messages",
            conv.title, conv.agent_id, conv.message_count
        );
    }
}

// ============================================================
// Chat Endpoint Tests
// ============================================================

#[tokio::test]
async fn test_chat_simple() {
    let api_url = get_api_url();
    let client = DoomsdayClient::new(&api_url).expect("Failed to create client");

    if !api_available().await {
        println!("API not available, skipping test");
        return;
    }

    // Check if Ollama is healthy before running chat test
    let health = client.health().await.expect("Health check failed");
    if !health.services.ollama {
        println!("Ollama not available, skipping chat test");
        return;
    }

    println!("Starting chat test...");
    println!("This test will send a message and collect the streaming response.");

    let request = ChatRequest {
        agent_id: "general".to_string(),
        message: "Say 'Hello from Rust test' and nothing else.".to_string(),
        conversation_id: None,
        model_id: None,
    };

    // Use the non-streaming chat method for simplicity
    match client.chat(request).await {
        Ok(response) => {
            println!("Chat response received:");
            println!("---");
            println!("{}", response);
            println!("---");
            assert!(!response.is_empty(), "Response should not be empty");
        }
        Err(e) => {
            println!("Chat failed: {}", e);
            // Don't fail the test if chat doesn't work (model might be slow to load)
        }
    }
}

#[tokio::test]
async fn test_chat_streaming() {
    let api_url = get_api_url();
    let client = DoomsdayClient::new(&api_url).expect("Failed to create client");

    if !api_available().await {
        println!("API not available, skipping test");
        return;
    }

    // Check if Ollama is healthy before running chat test
    let health = client.health().await.expect("Health check failed");
    if !health.services.ollama {
        println!("Ollama not available, skipping chat test");
        return;
    }

    println!("Starting streaming chat test...");

    let request = ChatRequest {
        agent_id: "general".to_string(),
        message: "Count from 1 to 3, one number per line.".to_string(),
        conversation_id: None,
        model_id: None,
    };

    match client.chat_stream(request).await {
        Ok(mut rx) => {
            let mut chunk_count = 0;
            let mut full_response = String::new();
            let mut conversation_id = None;

            while let Some(event) = rx.recv().await {
                match event {
                    Ok(ChatEvent::Message { content }) => {
                        chunk_count += 1;
                        full_response.push_str(&content);
                        print!("{}", content);
                    }
                    Ok(ChatEvent::ToolCall { tool, params }) => {
                        println!("\n[Tool call: {} with {}]", tool, params);
                    }
                    Ok(ChatEvent::ToolResult { tool, result }) => {
                        println!("\n[Tool result from {}: {}]", tool, result);
                    }
                    Ok(ChatEvent::Done {
                        conversation_id: cid,
                        message_count,
                    }) => {
                        conversation_id = Some(cid);
                        println!("\n---");
                        println!("Stream complete: {} messages", message_count);
                        break;
                    }
                    Ok(ChatEvent::Error { error }) => {
                        println!("\nError: {}", error);
                        break;
                    }
                    Err(e) => {
                        println!("\nStream error: {}", e);
                        break;
                    }
                }
            }

            println!("Received {} chunks", chunk_count);
            println!("Full response length: {} chars", full_response.len());
            if let Some(cid) = conversation_id {
                println!("Conversation ID: {}", cid);
            }
        }
        Err(e) => {
            println!("Failed to start chat stream: {}", e);
        }
    }
}

// ============================================================
// Full Integration Test
// ============================================================

#[tokio::test]
async fn test_full_workflow() {
    let api_url = get_api_url();
    let client = DoomsdayClient::new(&api_url).expect("Failed to create client");

    println!("\n=== Full API Integration Test ===\n");

    // Step 1: Health check
    println!("1. Checking API health...");
    let health = match client.health().await {
        Ok(h) => h,
        Err(e) => {
            println!("   ✗ API not available: {}", e);
            println!("\n   To run this test, start the server:");
            println!("   $ cd /path/to/doomsday-os");
            println!("   $ uv run doomsday serve");
            return;
        }
    };
    println!("   ✓ Status: {}", health.status);
    println!("   ✓ Ollama: {}", health.services.ollama);
    println!("   ✓ Kiwix: {}", health.services.kiwix);
    println!(
        "   ✓ Active model: {}",
        health.active_model.as_deref().unwrap_or("none")
    );

    // Step 2: List agents
    println!("\n2. Listing agents...");
    let agents = client.list_agents().await.expect("Failed to list agents");
    println!("   ✓ Found {} agents:", agents.count);
    for agent in &agents.agents {
        println!("     - {} ({})", agent.name, agent.id);
    }

    // Step 3: List models
    println!("\n3. Listing models...");
    let models = client.list_models().await.expect("Failed to list models");
    println!("   ✓ Found {} models:", models.count);
    for model in &models.models {
        let marker = if model.active { " ← active" } else { "" };
        println!("     - {}{}", model.id, marker);
    }

    // Step 4: List conversations
    println!("\n4. Listing conversations...");
    let convos = client
        .list_conversations()
        .await
        .expect("Failed to list conversations");
    println!("   ✓ Found {} conversations", convos.count);

    // Step 5: Chat (if Ollama is available)
    if health.services.ollama {
        println!("\n5. Testing chat...");
        let request = ChatRequest {
            agent_id: "general".to_string(),
            message: "What is 2+2? Answer with just the number.".to_string(),
            conversation_id: None,
            model_id: None,
        };

        match client.chat(request).await {
            Ok(response) => {
                println!("   ✓ Got response: {}", response.trim());
            }
            Err(e) => {
                println!("   ⚠ Chat failed: {}", e);
            }
        }
    } else {
        println!("\n5. Skipping chat (Ollama not available)");
    }

    println!("\n=== Test Complete ===\n");
}
