//! UI rendering module.
//!
//! Contains the main UI layout and rendering logic using ratatui.

use crate::app::{App, Focus, Mode};
use ratatui::{
    layout::{Alignment, Constraint, Direction, Layout, Rect},
    style::{Color, Modifier, Style, Stylize},
    text::{Line, Span},
    widgets::{Block, Borders, Clear, List, ListItem, Paragraph, Wrap},
    Frame,
};

// ============================================================
// Colors and Styles
// ============================================================

/// Application color scheme.
pub mod colors {
    use ratatui::style::Color;

    pub const BACKGROUND: Color = Color::Reset;
    pub const PRIMARY: Color = Color::Cyan;
    pub const SECONDARY: Color = Color::Green;
    pub const ACCENT: Color = Color::Yellow;
    pub const ERROR: Color = Color::Red;
    pub const DIM: Color = Color::DarkGray;
    pub const HIGHLIGHT: Color = Color::LightCyan;
}

/// Get the border style based on focus state.
fn border_style(is_focused: bool) -> Style {
    if is_focused {
        Style::default().fg(colors::PRIMARY)
    } else {
        Style::default().fg(colors::DIM)
    }
}

// ============================================================
// Main Render Function
// ============================================================

/// Render the entire application UI.
pub fn render(frame: &mut Frame, app: &mut App) {
    // Create the main layout
    let chunks = Layout::default()
        .direction(Direction::Vertical)
        .constraints([
            Constraint::Length(3),  // Header
            Constraint::Min(10),    // Main content
            Constraint::Length(3),  // Input
            Constraint::Length(1),  // Status bar
        ])
        .split(frame.area());

    // Render header
    render_header(frame, app, chunks[0]);

    // Split main content into sidebar and chat
    let main_chunks = Layout::default()
        .direction(Direction::Horizontal)
        .constraints([
            Constraint::Length(25), // Sidebar
            Constraint::Min(40),    // Chat area
        ])
        .split(chunks[1]);

    // Render sidebar
    render_sidebar(frame, app, main_chunks[0]);

    // Render chat area
    render_chat(frame, app, main_chunks[1]);

    // Render input area
    render_input(frame, app, chunks[2]);

    // Render status bar
    render_status_bar(frame, app, chunks[3]);

    // Render modals on top if needed
    match app.mode {
        Mode::HelpModal => render_help_modal(frame, app),
        Mode::AgentModal => render_agent_modal(frame, app),
        Mode::ModelModal => render_model_modal(frame, app),
        Mode::KiwixModal => render_kiwix_modal(frame, app),
        _ => {}
    }
}

// ============================================================
// Header
// ============================================================

fn render_header(frame: &mut Frame, app: &App, area: Rect) {
    let model_name = app
        .active_model_id
        .as_deref()
        .unwrap_or("no model");

    let agent_name = app
        .current_agent()
        .map(|a| a.name.as_str())
        .unwrap_or("No Agent");

    // Build status indicators
    let ollama_status = if app.health.ollama_ok { "●" } else { "○" };
    let kiwix_status = if app.health.kiwix_ok { "●" } else { "○" };

    let header_text = Line::from(vec![
        Span::styled("DOOMSDAY OS", Style::default().fg(colors::PRIMARY).bold()),
        Span::raw("  │  "),
        Span::styled(format!("Model: {}", model_name), Style::default().fg(colors::SECONDARY)),
        Span::raw("  │  "),
        Span::styled(format!("Agent: {}", agent_name), Style::default().fg(colors::ACCENT)),
        Span::raw("  │  "),
        Span::styled(format!("Ollama {} ", ollama_status), 
            Style::default().fg(if app.health.ollama_ok { colors::SECONDARY } else { colors::ERROR })),
        Span::styled(format!("Kiwix {}", kiwix_status),
            Style::default().fg(if app.health.kiwix_ok { colors::SECONDARY } else { colors::ERROR })),
    ]);

    let header = Paragraph::new(header_text)
        .alignment(Alignment::Center)
        .block(
            Block::default()
                .borders(Borders::ALL)
                .border_style(Style::default().fg(colors::PRIMARY))
                .title(" Doomsday TUI "),
        );

    frame.render_widget(header, area);
}

// ============================================================
// Sidebar (Conversations)
// ============================================================

fn render_sidebar(frame: &mut Frame, app: &App, area: Rect) {
    let is_focused = app.focus == Focus::Sidebar && app.mode == Mode::Normal;

    let items: Vec<ListItem> = app
        .conversations
        .iter()
        .enumerate()
        .map(|(i, conv)| {
            let style = if i == app.selected_conversation_idx && is_focused {
                Style::default()
                    .fg(colors::HIGHLIGHT)
                    .add_modifier(Modifier::BOLD)
            } else if i == app.selected_conversation_idx {
                Style::default().fg(colors::PRIMARY)
            } else {
                Style::default().fg(Color::White)
            };

            // Truncate title if too long
            let title = if conv.title.len() > 20 {
                format!("{}...", &conv.title[..17])
            } else {
                conv.title.clone()
            };

            // Add agent icon
            let icon = match conv.agent_id.as_str() {
                "medical" => "⚕️ ",
                "survival" => "🏕️ ",
                _ => "💬 ",
            };

            let prefix = if i == app.selected_conversation_idx {
                "> "
            } else {
                "  "
            };

            ListItem::new(Line::from(vec![
                Span::styled(prefix, style),
                Span::raw(icon),
                Span::styled(title, style),
            ]))
        })
        .collect();

    let title = format!(" Conversations ({}) ", app.conversations.len());

    let list = List::new(items).block(
        Block::default()
            .borders(Borders::ALL)
            .border_style(border_style(is_focused))
            .title(title),
    );

    frame.render_widget(list, area);
}

// ============================================================
// Chat Area
// ============================================================

fn render_chat(frame: &mut Frame, app: &mut App, area: Rect) {
    let is_focused = app.focus == Focus::Chat && app.mode == Mode::Normal;

    let messages: Vec<Line> = if let Some(conv) = &app.current_conversation {
        conv.messages
            .iter()
            .flat_map(|msg| {
                let (prefix, style) = match msg.role.as_str() {
                    "user" => ("You: ", Style::default().fg(colors::PRIMARY)),
                    "assistant" => ("Assistant: ", Style::default().fg(colors::SECONDARY)),
                    "tool" => ("", Style::default().fg(colors::DIM)),
                    _ => ("", Style::default()),
                };

                let mut lines: Vec<Line> = Vec::new();
                
                // Handle tool messages specially
                if msg.role == "tool" {
                    if let Some(tool_name) = &msg.tool_name {
                        lines.push(Line::from(vec![
                            Span::styled("🔧 ", Style::default().fg(colors::ACCENT)),
                            Span::styled(tool_name.clone(), Style::default().fg(colors::ACCENT).add_modifier(ratatui::style::Modifier::BOLD)),
                        ]));
                        // Show truncated result
                        let result_preview = if msg.content.len() > 100 {
                            format!("{}...", &msg.content.chars().take(100).collect::<String>())
                        } else {
                            msg.content.clone()
                        };
                        lines.push(Line::from(Span::styled(
                            format!("  └─ {}", result_preview),
                            Style::default().fg(colors::DIM),
                        )));
                    }
                } else {
                    // Regular message rendering
                    lines.push(Line::from(Span::styled(
                        format!("{}{}", prefix, msg.content.lines().next().unwrap_or("")),
                        style,
                    )));

                    // Add remaining lines
                    for line in msg.content.lines().skip(1) {
                        lines.push(Line::from(Span::styled(
                            format!("  {}", line),
                            style,
                        )));
                    }
                }

                lines.push(Line::from("")); // Empty line between messages
                lines
            })
            .collect()
    } else {
        // Empty chat - show DoomsdayOS ASCII art
        vec![
            Line::from(""),
            Line::from(""),
            Line::from(Span::styled(
                "██████╗  ██████╗  ██████╗ ███╗   ███╗███████╗██████╗  █████╗ ██╗   ██╗ ██████╗ ███████╗",
                Style::default().fg(colors::PRIMARY),
            )),
            Line::from(Span::styled(
                "██╔══██╗██╔═══██╗██╔═══██╗████╗ ████║██╔════╝██╔══██╗██╔══██╗╚██╗ ██╔╝██╔═══██╗██╔════╝",
                Style::default().fg(colors::PRIMARY),
            )),
            Line::from(Span::styled(
                "██║  ██║██║   ██║██║   ██║██╔████╔██║███████╗██║  ██║███████║ ╚████╔╝ ██║   ██║███████╗",
                Style::default().fg(colors::PRIMARY),
            )),
            Line::from(Span::styled(
                "██║  ██║██║   ██║██║   ██║██║╚██╔╝██║╚════██║██║  ██║██╔══██║  ╚██╔╝  ██║   ██║╚════██║",
                Style::default().fg(colors::PRIMARY),
            )),
            Line::from(Span::styled(
                "██████╔╝╚██████╔╝╚██████╔╝██║ ╚═╝ ██║███████║██████╔╝██║  ██║   ██║   ╚██████╔╝███████║",
                Style::default().fg(colors::PRIMARY),
            )),
            Line::from(Span::styled(
                "╚═════╝  ╚═════╝  ╚═════╝ ╚═╝     ╚═╝╚══════╝╚═════╝ ╚═╝  ╚═╝   ╚═╝    ╚═════╝ ╚══════╝",
                Style::default().fg(colors::PRIMARY),
            )),
            Line::from(""),
            Line::from(Span::styled(
                "            AI Agents for the End of the World",
                Style::default().fg(colors::DIM),
            )),
            Line::from(""),
        ]
    };

    // Add pending response if streaming
    let mut display_lines = messages;
    
    // Show current tool call if any
    if let Some(ref tool_call) = app.current_tool_call {
        display_lines.push(Line::from(vec![
            Span::styled("🔧 ", Style::default().fg(colors::ACCENT)),
            Span::styled(
                format!("Calling {}...", tool_call.tool_name),
                Style::default().fg(colors::ACCENT).add_modifier(ratatui::style::Modifier::ITALIC),
            ),
        ]));
        if let Some(ref result) = tool_call.result {
            let preview = if result.len() > 50 {
                format!("{}...", &result.chars().take(50).collect::<String>())
            } else {
                result.clone()
            };
            display_lines.push(Line::from(Span::styled(
                format!("  └─ {}", preview),
                Style::default().fg(colors::DIM),
            )));
        }
    }
    
    if app.is_streaming && !app.pending_response.is_empty() {
        display_lines.push(Line::from(Span::styled(
            format!("Assistant: {}", app.pending_response),
            Style::default().fg(colors::SECONDARY),
        )));
        display_lines.push(Line::from(Span::styled(
            "▌",
            Style::default().fg(colors::ACCENT),
        )));
    } else if app.is_streaming {
        // Show thinking indicator when streaming but no response yet
        display_lines.push(Line::from(Span::styled(
            "Assistant: thinking...",
            Style::default().fg(colors::DIM).add_modifier(ratatui::style::Modifier::ITALIC),
        )));
    }

    let title = if let Some(conv) = &app.current_conversation {
        format!(" {} ", conv.title)
    } else {
        " New Conversation ".to_string()
    };

    // Calculate the maximum safe scroll value to prevent overflow in ratatui
    // The inner height is area height minus 2 for borders
    let inner_height = area.height.saturating_sub(2) as usize;
    let total_lines = display_lines.len();
    let max_scroll = total_lines.saturating_sub(inner_height);
    // Clamp scroll to the valid range and ensure it fits in u16
    let clamped_scroll = app.chat_scroll.min(max_scroll).min(u16::MAX as usize);
    // Update app state so navigation (j/k) works correctly after G
    app.chat_scroll = clamped_scroll;
    let clamped_scroll = clamped_scroll as u16;

    let chat = Paragraph::new(display_lines)
        .wrap(Wrap { trim: false })
        .scroll((clamped_scroll, 0))
        .block(
            Block::default()
                .borders(Borders::ALL)
                .border_style(border_style(is_focused))
                .title(title),
        );

    frame.render_widget(chat, area);
}

// ============================================================
// Input Area
// ============================================================

fn render_input(frame: &mut Frame, app: &App, area: Rect) {
    let is_focused = app.focus == Focus::Input || app.mode == Mode::Input;
    let is_input_mode = app.mode == Mode::Input;
    let is_command_mode = app.mode == Mode::Command;

    let (content, title) = if is_command_mode {
        (format!(":{}", app.command_buffer), " Command ")
    } else {
        let cursor = if is_input_mode { "▌" } else { "" };
        (
            format!("{}{}", app.input_buffer, cursor),
            " Message (Enter to send, Esc to cancel) ",
        )
    };

    let style = if is_input_mode || is_command_mode {
        Style::default().fg(colors::PRIMARY)
    } else {
        Style::default().fg(colors::DIM)
    };

    let input = Paragraph::new(content)
        .style(style)
        .block(
            Block::default()
                .borders(Borders::ALL)
                .border_style(border_style(is_focused || is_input_mode))
                .title(title),
        );

    frame.render_widget(input, area);
}

// ============================================================
// Status Bar
// ============================================================

fn render_status_bar(frame: &mut Frame, app: &App, area: Rect) {
    let mode_str = match app.mode {
        Mode::Normal => "NORMAL",
        Mode::Input => "INPUT",
        Mode::Command => "COMMAND",
        Mode::AgentModal => "AGENT",
        Mode::ModelModal => "MODEL",
        Mode::HelpModal => "HELP",
        Mode::KiwixModal => "KIWIX",
    };

    let help_hint = "Press ? for help";

    let status_content = if let Some(msg) = &app.status_message {
        msg.clone()
    } else {
        match app.mode {
            Mode::Normal => "[i] Input  [n] New  [a] Agent  [m] Model  [q] Quit".to_string(),
            Mode::Input => "[Enter] Send  [Esc] Cancel".to_string(),
            Mode::Command => "[Enter] Execute  [Esc] Cancel".to_string(),
            _ => "[Esc] Close  [j/k] Navigate  [Enter] Select".to_string(),
        }
    };

    // Calculate padding for right-aligned help hint
    let total_width = area.width as usize;
    let mode_len = mode_str.len() + 3; // " MODE "
    let hint_len = help_hint.len();
    let status_len = status_content.len();
    let padding = total_width.saturating_sub(mode_len + 2 + status_len + hint_len + 2);

    let status_line = Line::from(vec![
        Span::styled(
            format!(" {} ", mode_str),
            Style::default()
                .fg(Color::Black)
                .bg(colors::PRIMARY)
                .bold(),
        ),
        Span::raw(" "),
        Span::styled(status_content, Style::default().fg(colors::DIM)),
        Span::raw(" ".repeat(padding)),
        Span::styled(help_hint, Style::default().fg(colors::DIM)),
    ]);

    let status_bar = Paragraph::new(status_line);
    frame.render_widget(status_bar, area);
}

// ============================================================
// Modals
// ============================================================

fn centered_rect(percent_x: u16, percent_y: u16, r: Rect) -> Rect {
    let popup_layout = Layout::default()
        .direction(Direction::Vertical)
        .constraints([
            Constraint::Percentage((100 - percent_y) / 2),
            Constraint::Percentage(percent_y),
            Constraint::Percentage((100 - percent_y) / 2),
        ])
        .split(r);

    Layout::default()
        .direction(Direction::Horizontal)
        .constraints([
            Constraint::Percentage((100 - percent_x) / 2),
            Constraint::Percentage(percent_x),
            Constraint::Percentage((100 - percent_x) / 2),
        ])
        .split(popup_layout[1])[1]
}

fn render_help_modal(frame: &mut Frame, _app: &App) {
    let area = centered_rect(60, 70, frame.area());

    // Clear the area behind the modal
    frame.render_widget(Clear, area);

    let help_text = vec![
        Line::from(Span::styled("Keybindings", Style::default().bold())),
        Line::from(""),
        Line::from(Span::styled("Navigation", Style::default().fg(colors::PRIMARY))),
        Line::from("  Tab       Cycle focus"),
        Line::from("  j/k       Scroll down/up"),
        Line::from("  g/G       Go to top/bottom"),
        Line::from("  {/}       Page up/down"),
        Line::from("  Ctrl+u/d  Half page up/down"),
        Line::from("  c         Focus conversations"),
        Line::from(""),
        Line::from(Span::styled("Actions", Style::default().fg(colors::PRIMARY))),
        Line::from("  i/Enter   Enter input mode"),
        Line::from("  n         New conversation"),
        Line::from("  a         Select agent"),
        Line::from("  m         Select model"),
        Line::from("  o         Open Kiwix browser"),
        Line::from("  :         Enter command mode"),
        Line::from(""),
        Line::from(Span::styled("Commands", Style::default().fg(colors::PRIMARY))),
        Line::from("  :q/:quit  Quit application"),
        Line::from("  :help     Show this help"),
        Line::from("  :model X  Switch to model X"),
        Line::from(""),
        Line::from(Span::styled("Note: Esc returns to normal mode (does not quit)", Style::default().fg(colors::DIM))),
        Line::from(Span::styled("Press Esc or ? to close", Style::default().fg(colors::DIM))),
    ];

    let help = Paragraph::new(help_text).block(
        Block::default()
            .borders(Borders::ALL)
            .border_style(Style::default().fg(colors::PRIMARY))
            .title(" Help "),
    );

    frame.render_widget(help, area);
}

fn render_agent_modal(frame: &mut Frame, app: &App) {
    let area = centered_rect(50, 50, frame.area());

    // Clear the area behind the modal
    frame.render_widget(Clear, area);

    let items: Vec<ListItem> = app
        .agents
        .iter()
        .enumerate()
        .map(|(i, agent)| {
            let style = if i == app.selected_agent_idx {
                Style::default()
                    .fg(colors::HIGHLIGHT)
                    .add_modifier(Modifier::BOLD)
            } else {
                Style::default()
            };

            let prefix = if i == app.selected_agent_idx {
                "> "
            } else {
                "  "
            };

            ListItem::new(vec![
                Line::from(Span::styled(
                    format!("{}{}", prefix, agent.name),
                    style,
                )),
                Line::from(Span::styled(
                    format!("    {}", agent.description),
                    Style::default().fg(colors::DIM),
                )),
            ])
        })
        .collect();

    let list = List::new(items).block(
        Block::default()
            .borders(Borders::ALL)
            .border_style(Style::default().fg(colors::ACCENT))
            .title(" Select Agent "),
    );

    frame.render_widget(list, area);
}

fn render_model_modal(frame: &mut Frame, app: &App) {
    let area = centered_rect(50, 50, frame.area());

    // Clear the area behind the modal
    frame.render_widget(Clear, area);

    let items: Vec<ListItem> = app
        .models
        .iter()
        .enumerate()
        .map(|(i, model)| {
            let is_selected = i == app.selected_model_idx;
            let is_active = app.active_model_id.as_deref() == Some(&model.id);
            
            let style = if is_selected {
                Style::default()
                    .fg(colors::HIGHLIGHT)
                    .add_modifier(Modifier::BOLD)
            } else if is_active {
                Style::default().fg(colors::SECONDARY)
            } else {
                Style::default()
            };

            let prefix = if is_selected { "> " } else { "  " };
            let active_marker = if is_active { " ✓ (active)" } else { "" };

            ListItem::new(Line::from(Span::styled(
                format!("{}{}{}", prefix, model.name, active_marker),
                style,
            )))
        })
        .collect();

    let list = List::new(items).block(
        Block::default()
            .borders(Borders::ALL)
            .border_style(Style::default().fg(colors::ACCENT))
            .title(" Select Model (Enter to switch) "),
    );

    frame.render_widget(list, area);
}

fn render_kiwix_modal(frame: &mut Frame, app: &App) {
    let area = centered_rect(60, 50, frame.area());

    // Clear the area behind the modal
    frame.render_widget(Clear, area);

    if app.kiwix_books.is_empty() {
        // No books found - show message
        let message = vec![
            Line::from(""),
            Line::from(Span::styled(
                "No Kiwix books detected.",
                Style::default().fg(colors::DIM),
            )),
            Line::from(""),
            Line::from("Press Enter to open Kiwix main page in browser."),
            Line::from(""),
            Line::from(Span::styled(
                "Requires: w3m, lynx, links, or elinks",
                Style::default().fg(colors::DIM),
            )),
        ];

        let para = Paragraph::new(message).block(
            Block::default()
                .borders(Borders::ALL)
                .border_style(Style::default().fg(colors::ACCENT))
                .title(" Kiwix Browser "),
        );

        frame.render_widget(para, area);
    } else {
        // Show book list
        let items: Vec<ListItem> = app
            .kiwix_books
            .iter()
            .enumerate()
            .map(|(i, book)| {
                let is_selected = i == app.selected_book_idx;
                
                let style = if is_selected {
                    Style::default()
                        .fg(colors::HIGHLIGHT)
                        .add_modifier(Modifier::BOLD)
                } else {
                    Style::default()
                };

                let prefix = if is_selected { "> " } else { "  " };

                ListItem::new(vec![
                    Line::from(Span::styled(
                        format!("{}{}", prefix, book.title),
                        style,
                    )),
                    Line::from(Span::styled(
                        format!("    {}", book.id),
                        Style::default().fg(colors::DIM),
                    )),
                ])
            })
            .collect();

        let list = List::new(items).block(
            Block::default()
                .borders(Borders::ALL)
                .border_style(Style::default().fg(colors::ACCENT))
                .title(" Select Book to Open (Enter to browse) "),
        );

        frame.render_widget(list, area);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_border_style_focused() {
        let style = border_style(true);
        assert_eq!(style.fg, Some(colors::PRIMARY));
    }

    #[test]
    fn test_border_style_unfocused() {
        let style = border_style(false);
        assert_eq!(style.fg, Some(colors::DIM));
    }

    #[test]
    fn test_centered_rect() {
        let area = Rect::new(0, 0, 100, 50);
        let centered = centered_rect(50, 50, area);
        
        // Should be roughly centered
        assert!(centered.x > 0);
        assert!(centered.y > 0);
        assert!(centered.width < area.width);
        assert!(centered.height < area.height);
    }
}
