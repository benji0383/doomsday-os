//! Doomsday TUI - Terminal User Interface for Doomsday OS
//!
//! A Rust-based TUI client for interacting with the Doomsday Agent Runtime API.
//!
//! ## Modules
//!
//! - [`api`] - HTTP client for the Doomsday Agent Runtime API
//! - [`app`] - Main TUI application state and event loop
//! - [`events`] - Keyboard and terminal event handling
//! - [`ui`] - UI rendering logic
//! - [`widgets`] - Custom ratatui widgets

pub mod api;
pub mod app;
pub mod events;
pub mod ui;
pub mod widgets;
