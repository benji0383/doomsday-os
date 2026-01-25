"""
CSS theme for Doomsday OS TUI.

Dark theme with high-contrast, readable colors.
"""

DOOMSDAY_CSS = """
/* ============================================================
   Base Colors & Variables
   ============================================================ */

$background: #1a1a2e;
$surface: #16213e;
$surface-light: #1f3460;
$primary: #4ade80;
$primary-dim: #22c55e;
$secondary: #60a5fa;
$secondary-dim: #3b82f6;
$accent: #f472b6;
$error: #ef4444;
$warning: #fbbf24;
$text: #f8fafc;
$text-dim: #94a3b8;
$border: #334155;
$highlight: #fef08a;

/* ============================================================
   Screen & App Base
   ============================================================ */

Screen {
    background: $background;
    color: $text;
}

/* ============================================================
   Header
   ============================================================ */

Header {
    background: $surface;
    color: $primary;
}

#header {
    dock: top;
    height: 3;
    background: $surface;
    border-bottom: solid $border;
    padding: 0 1;
}

#app-title {
    content-align: left middle;
    width: auto;
    color: $primary;
    text-style: bold;
}

/* ============================================================
   Sidebar (Conversations)
   ============================================================ */

#sidebar {
    dock: left;
    width: 32;
    background: $surface;
    border-right: solid $border;
}

#sidebar-header {
    height: 3;
    padding: 0 1;
    background: $surface-light;
    border-bottom: solid $border;
    content-align: center middle;
    color: $secondary;
    text-style: bold;
}

#conversation-list {
    height: 1fr;
    padding: 1;
}

.conversation-item {
    height: 3;
    padding: 0 1;
    margin: 0 0 1 0;
    background: $surface-light;
    color: $text;
    border: none;
}

.conversation-item:hover {
    background: $border;
}

.conversation-item.-selected {
    background: $primary-dim;
    color: $background;
    border-left: wide $primary;
}

.conversation-title {
    width: 1fr;
    color: $text;
}

.conversation-agent {
    width: auto;
    color: $text-dim;
    text-style: italic;
}

/* ============================================================
   Main Chat Area
   ============================================================ */

#main-container {
    height: 1fr;
}

#chat-area {
    height: 1fr;
    background: $background;
}

#messages {
    height: 1fr;
    padding: 1 2;
    overflow-y: auto;
}

/* ============================================================
   Messages
   ============================================================ */

.message {
    margin: 1 0;
    padding: 1;
    background: $surface;
    border: solid $border;
    width: 100%;
}

.message.-user {
    background: $surface-light;
    border-left: wide $secondary;
}

.message.-assistant {
    background: $surface;
    border-left: wide $primary;
}

.message.-tool {
    background: $surface-light;
    border-left: wide $warning;
    color: $text-dim;
}

.message-role {
    color: $primary;
    text-style: bold;
    margin-bottom: 1;
}

.message-role.-user {
    color: $secondary;
}

.message-content {
    color: $text;
}

.tool-name {
    color: $warning;
    text-style: bold;
}

.tool-result {
    color: $text-dim;
    margin-top: 1;
}

/* ============================================================
   Citations
   ============================================================ */

.citation {
    background: $surface-light;
    padding: 0 1;
    margin: 1 0;
    border-left: wide $secondary-dim;
}

.citation-title {
    color: $secondary;
    text-style: bold;
}

.citation-source {
    color: $text-dim;
    text-style: italic;
}

/* ============================================================
   Input Area
   ============================================================ */

#input-area {
    dock: bottom;
    height: auto;
    max-height: 10;
    background: $surface;
    border-top: solid $border;
    padding: 1;
}

#message-input {
    width: 1fr;
    height: auto;
    min-height: 3;
    max-height: 8;
    background: $surface-light;
    color: $text;
    border: solid $border;
    padding: 1;
}

#message-input:focus {
    border: solid $primary;
}

#message-input.--placeholder {
    color: $text-dim;
}

#send-button {
    dock: right;
    width: auto;
    height: 3;
    margin: 0 0 0 1;
    background: $primary-dim;
    color: $background;
    text-style: bold;
    border: none;
}

#send-button:hover {
    background: $primary;
}

#send-button:focus {
    background: $primary;
}

#send-button.-disabled {
    background: $border;
    color: $text-dim;
}

/* ============================================================
   Status Bar
   ============================================================ */

#status-bar {
    dock: bottom;
    height: 1;
    background: $surface;
    border-top: solid $border;
    padding: 0 1;
}

.status-indicator {
    width: auto;
    margin-right: 2;
}

.status-indicator.-ok {
    color: $primary;
}

.status-indicator.-error {
    color: $error;
}

.status-indicator.-warning {
    color: $warning;
}

.status-text {
    width: 1fr;
    color: $text-dim;
    content-align: right middle;
}

/* ============================================================
   Loading & Thinking Indicators
   ============================================================ */

.loading {
    width: 100%;
    height: auto;
    content-align: center middle;
    color: $primary;
}

.thinking {
    color: $primary-dim;
    text-style: italic;
}

/* ============================================================
   Empty States & Welcome Screen
   ============================================================ */

.empty-state {
    width: 100%;
    height: 1fr;
    content-align: center middle;
    color: $text-dim;
}

.empty-state-title {
    color: $text;
    text-style: bold;
    text-align: center;
}

.empty-state-hint {
    color: $text-dim;
    text-align: center;
    margin-top: 1;
}

/* ============================================================
   Welcome Screen
   ============================================================ */

#welcome-screen {
    width: 100%;
    height: 100%;
    align: center middle;
    background: $background;
    layer: welcome;
}

#welcome-container {
    width: 80;
    height: auto;
    align: center middle;
    padding: 2;
}

.logo-text {
    text-align: center;
    color: $primary;
}

.welcome-title {
    text-align: center;
    color: $text;
    text-style: bold;
    margin-top: 1;
}

.welcome-subtitle {
    text-align: center;
    color: $text-dim;
    margin-bottom: 2;
}

#help-box {
    width: 100%;
    height: auto;
    background: $surface;
    border: round $border;
    padding: 2;
    margin-top: 2;
}

.help-title {
    text-align: center;
    color: $secondary;
    text-style: bold;
    margin-bottom: 1;
}

.help-section {
    margin: 1 0;
}

.help-section-title {
    color: $accent;
    text-style: bold;
}

.help-item {
    color: $text;
    margin-left: 2;
}

.help-key {
    color: $highlight;
    text-style: bold;
}

.help-desc {
    color: $text-dim;
}

/* ============================================================
   Mode Indicator
   ============================================================ */

#mode-indicator {
    dock: bottom;
    height: 1;
    background: $surface-light;
    padding: 0 1;
    color: $text;
}

#mode-indicator.-command {
    background: $secondary-dim;
    color: $text;
}

#mode-indicator.-insert {
    background: $primary-dim;
    color: $background;
}

/* ============================================================
   Agent Selector Modal
   ============================================================ */

AgentSelectorModal {
    align: center middle;
}

#agent-modal-container {
    width: 60;
    height: auto;
    max-height: 80%;
    background: $surface;
    border: round $primary;
    padding: 2;
}

.modal-title {
    text-align: center;
    color: $primary;
    text-style: bold;
    margin-bottom: 2;
}

.agent-option {
    height: 4;
    padding: 1;
    margin: 0 0 1 0;
    background: $surface-light;
    border: solid $border;
}

.agent-option:hover {
    background: $border;
    border: solid $primary;
}

.agent-option:focus {
    background: $border;
    border: solid $primary;
}

.agent-option.-selected {
    background: $primary-dim;
    color: $background;
    border: solid $primary;
}

.agent-name {
    color: $text;
    text-style: bold;
}

.agent-description {
    color: $text-dim;
}

/* ============================================================
   Scrollbars
   ============================================================ */

VerticalScroll > .scrollbar {
    background: $surface-light;
}

VerticalScroll > .scrollbar-thumb {
    background: $border;
}

VerticalScroll > .scrollbar-thumb:hover {
    background: $primary-dim;
}

/* ============================================================
   Command Palette
   ============================================================ */

CommandPalette {
    background: $surface;
    border: solid $primary;
}

CommandPalette > .command-palette--input {
    background: $surface-light;
    color: $text;
    border: solid $border;
}

CommandPalette > .command-palette--results {
    background: $surface;
}

/* ============================================================
   Footer / Help Bar
   ============================================================ */

Footer {
    background: $surface;
    color: $text-dim;
}

Footer > .footer--highlight {
    background: $surface-light;
    color: $primary;
}

Footer > .footer--key {
    background: $primary-dim;
    color: $background;
    text-style: bold;
}

Footer > .footer--description {
    color: $text-dim;
}

/* ============================================================
   New Chat Button
   ============================================================ */

#new-chat-btn {
    width: 100%;
    margin: 1;
    background: $primary-dim;
    color: $background;
    text-style: bold;
    border: none;
}

#new-chat-btn:hover {
    background: $primary;
}

/* ============================================================
   Current Agent Display
   ============================================================ */

#current-agent {
    height: 3;
    padding: 0 1;
    background: $surface-light;
    border-bottom: solid $border;
    content-align: center middle;
}

.agent-badge {
    color: $accent;
    text-style: bold;
}
"""
