"""
CSS theme for Doomsday OS TUI.

Dark cyberpunk-inspired theme with green/cyan accents.
"""

DOOMSDAY_CSS = """
/* ============================================================
   Base Colors & Variables
   ============================================================ */

$background: #0a0f14;
$surface: #101820;
$surface-light: #1a2530;
$primary: #00ff88;
$primary-dim: #00aa66;
$secondary: #00ccff;
$secondary-dim: #0099bb;
$error: #ff4444;
$warning: #ffaa00;
$text: #e0e8f0;
$text-dim: #8899aa;
$border: #2a3a4a;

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

#agent-selector {
    dock: right;
    width: auto;
    height: 3;
    padding: 0 1;
}

.agent-tab {
    width: auto;
    height: 1;
    padding: 0 2;
    background: $surface-light;
    color: $text-dim;
    margin: 0 1;
}

.agent-tab:hover {
    background: $border;
    color: $text;
}

.agent-tab.-active {
    background: $primary-dim;
    color: $background;
    text-style: bold;
}

/* ============================================================
   Sidebar (Conversations)
   ============================================================ */

#sidebar {
    dock: left;
    width: 30;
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

#main {
    height: 1fr;
}

#chat-container {
    height: 1fr;
    background: $background;
}

#message-list {
    height: 1fr;
    padding: 1 2;
    overflow-y: auto;
}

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
    text-style: italic;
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

.tool-call {
    background: $surface-light;
    padding: 1;
    margin: 1 0;
    border: dashed $warning;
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
   Empty States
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
"""
