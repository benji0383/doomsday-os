//! Custom widgets module.
//!
//! Contains custom ratatui widgets for the TUI.

use ratatui::{
    buffer::Buffer,
    layout::Rect,
    style::{Color, Style},
    text::{Line, Span},
    widgets::{Block, Borders, Widget},
};

// ============================================================
// Loading Spinner Widget
// ============================================================

/// A simple loading spinner widget.
pub struct LoadingSpinner {
    /// Current frame of the spinner animation.
    frame: usize,
    /// Style for the spinner.
    style: Style,
}

impl LoadingSpinner {
    const FRAMES: &'static [&'static str] = &["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"];

    /// Create a new loading spinner.
    pub fn new(frame: usize) -> Self {
        Self {
            frame,
            style: Style::default().fg(Color::Cyan),
        }
    }

    /// Set the style of the spinner.
    pub fn style(mut self, style: Style) -> Self {
        self.style = style;
        self
    }

    /// Get the current spinner character.
    pub fn char(&self) -> &'static str {
        Self::FRAMES[self.frame % Self::FRAMES.len()]
    }
}

impl Widget for LoadingSpinner {
    fn render(self, area: Rect, buf: &mut Buffer) {
        if area.width == 0 || area.height == 0 {
            return;
        }

        let spinner_char = self.char();
        buf.set_string(area.x, area.y, spinner_char, self.style);
    }
}

// ============================================================
// Status Indicator Widget
// ============================================================

/// A status indicator (green/red dot).
pub struct StatusIndicator {
    /// Whether the status is OK.
    is_ok: bool,
    /// Label for the indicator.
    label: String,
}

impl StatusIndicator {
    /// Create a new status indicator.
    pub fn new(is_ok: bool, label: impl Into<String>) -> Self {
        Self {
            is_ok,
            label: label.into(),
        }
    }
}

impl Widget for StatusIndicator {
    fn render(self, area: Rect, buf: &mut Buffer) {
        if area.width == 0 || area.height == 0 {
            return;
        }

        let (symbol, color) = if self.is_ok {
            ("●", Color::Green)
        } else {
            ("○", Color::Red)
        };

        let text = format!("{} {}", symbol, self.label);
        buf.set_string(area.x, area.y, text, Style::default().fg(color));
    }
}

// ============================================================
// Message Bubble Widget
// ============================================================

/// Role of a message sender.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum MessageRole {
    User,
    Assistant,
    Tool,
}

/// A chat message bubble.
pub struct MessageBubble<'a> {
    /// The message content.
    content: &'a str,
    /// Role of the sender.
    role: MessageRole,
}

impl<'a> MessageBubble<'a> {
    /// Create a new message bubble.
    pub fn new(content: &'a str, role: MessageRole) -> Self {
        Self { content, role }
    }

    /// Get the style for this message role.
    fn style(&self) -> Style {
        match self.role {
            MessageRole::User => Style::default().fg(Color::Cyan),
            MessageRole::Assistant => Style::default().fg(Color::Green),
            MessageRole::Tool => Style::default().fg(Color::DarkGray),
        }
    }

    /// Get the prefix for this message role.
    fn prefix(&self) -> &'static str {
        match self.role {
            MessageRole::User => "You: ",
            MessageRole::Assistant => "Assistant: ",
            MessageRole::Tool => "Tool: ",
        }
    }
}

impl Widget for MessageBubble<'_> {
    fn render(self, area: Rect, buf: &mut Buffer) {
        if area.width == 0 || area.height == 0 {
            return;
        }

        let style = self.style();
        let prefix = self.prefix();
        let full_text = format!("{}{}", prefix, self.content);

        // Simple rendering - just write the text
        let mut y = area.y;
        for line in full_text.lines() {
            if y >= area.y + area.height {
                break;
            }
            let truncated: String = line.chars().take(area.width as usize).collect();
            buf.set_string(area.x, y, truncated, style);
            y += 1;
        }
    }
}

// ============================================================
// Keybinding Hint Widget
// ============================================================

/// A keybinding hint (e.g., "[q] Quit").
pub struct KeybindingHint {
    /// The key.
    key: String,
    /// The action description.
    action: String,
}

impl KeybindingHint {
    /// Create a new keybinding hint.
    pub fn new(key: impl Into<String>, action: impl Into<String>) -> Self {
        Self {
            key: key.into(),
            action: action.into(),
        }
    }

    /// Convert to a Line for rendering.
    pub fn to_line(&self) -> Line<'static> {
        Line::from(vec![
            Span::styled(
                format!("[{}]", self.key),
                Style::default().fg(Color::Yellow),
            ),
            Span::raw(" "),
            Span::styled(self.action.clone(), Style::default().fg(Color::DarkGray)),
        ])
    }
}

impl Widget for KeybindingHint {
    fn render(self, area: Rect, buf: &mut Buffer) {
        if area.width == 0 || area.height == 0 {
            return;
        }

        let line = self.to_line();
        buf.set_line(area.x, area.y, &line, area.width);
    }
}

// ============================================================
// Agent Card Widget
// ============================================================

/// A card displaying agent information.
pub struct AgentCard<'a> {
    /// Agent name.
    name: &'a str,
    /// Agent description.
    description: &'a str,
    /// Whether this agent is selected.
    selected: bool,
}

impl<'a> AgentCard<'a> {
    /// Create a new agent card.
    pub fn new(name: &'a str, description: &'a str, selected: bool) -> Self {
        Self {
            name,
            description,
            selected,
        }
    }
}

impl Widget for AgentCard<'_> {
    fn render(self, area: Rect, buf: &mut Buffer) {
        let border_style = if self.selected {
            Style::default().fg(Color::Cyan)
        } else {
            Style::default().fg(Color::DarkGray)
        };

        let block = Block::default()
            .borders(Borders::ALL)
            .border_style(border_style)
            .title(self.name);

        let inner = block.inner(area);
        block.render(area, buf);

        if inner.height > 0 {
            let desc: String = self
                .description
                .chars()
                .take((inner.width as usize).saturating_sub(2))
                .collect();
            buf.set_string(
                inner.x,
                inner.y,
                desc,
                Style::default().fg(Color::White),
            );
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_loading_spinner_frames() {
        let spinner = LoadingSpinner::new(0);
        assert_eq!(spinner.char(), "⠋");

        let spinner = LoadingSpinner::new(5);
        assert_eq!(spinner.char(), "⠴");

        // Test wrap-around
        let spinner = LoadingSpinner::new(10);
        assert_eq!(spinner.char(), "⠋");
    }

    #[test]
    fn test_message_bubble_prefix() {
        let bubble = MessageBubble::new("Hello", MessageRole::User);
        assert_eq!(bubble.prefix(), "You: ");

        let bubble = MessageBubble::new("Hi", MessageRole::Assistant);
        assert_eq!(bubble.prefix(), "Assistant: ");
    }

    #[test]
    fn test_keybinding_hint() {
        let hint = KeybindingHint::new("q", "Quit");
        let line = hint.to_line();
        assert!(!line.spans.is_empty());
    }
}
