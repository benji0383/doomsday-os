//! Event handling module.
//!
//! Handles keyboard and terminal events using crossterm.

use crate::api::ChatEvent;
use crossterm::event::{self, Event, KeyEvent};
use std::time::Duration;

// ============================================================
// Application Events
// ============================================================

/// Events that can occur in the application.
#[derive(Debug, Clone)]
pub enum AppEvent {
    /// A key was pressed.
    Key(KeyEvent),
    /// Terminal was resized.
    Resize(u16, u16),
    /// Tick event for animations/polling.
    Tick,
    /// A chat event from streaming response.
    Chat(ChatEvent),
    /// Chat error occurred.
    ChatError(String),
}

// ============================================================
// Event Handler
// ============================================================

/// Handles reading events from the terminal.
pub struct EventHandler {
    /// Tick rate for polling.
    tick_rate: Duration,
}

impl EventHandler {
    /// Create a new event handler.
    pub fn new(tick_rate: Duration) -> Self {
        Self { tick_rate }
    }

    /// Get the next event, waiting up to tick_rate.
    ///
    /// Returns None if no event is available within the tick period.
    pub async fn next(&mut self) -> Option<AppEvent> {
        // Use poll with timeout
        if event::poll(self.tick_rate).ok()? {
            match event::read().ok()? {
                Event::Key(key) => Some(AppEvent::Key(key)),
                Event::Resize(w, h) => Some(AppEvent::Resize(w, h)),
                _ => Some(AppEvent::Tick),
            }
        } else {
            Some(AppEvent::Tick)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_event_handler_creation() {
        let handler = EventHandler::new(Duration::from_millis(100));
        assert_eq!(handler.tick_rate, Duration::from_millis(100));
    }

    #[test]
    fn test_app_event_debug() {
        let event = AppEvent::Tick;
        assert_eq!(format!("{:?}", event), "Tick");

        let event = AppEvent::Resize(80, 24);
        assert!(format!("{:?}", event).contains("Resize"));
    }
}
